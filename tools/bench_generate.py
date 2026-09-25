"""
Benchmark veri seti uretir.

    python tools/bench_generate.py --list-docs        # belgeleri gor
    python tools/bench_generate.py --doc "Ozel Hukuk" --n 150
    python tools/bench_generate.py --n 150               # tum belgeler

Ne yapar:
    1. OpenSearch'ten rastgele child chunk ceker
       (--doc verilirse sadece o belgeden)
    2. Her chunk icin GLM'e "bu metinden cevaplanabilecek bir
       hukuk sorusu yaz" der
    3. Soruyu, dogru chunk_id'yi ve metadata'yi kaydeder

Ciktilar:
    benchmark/dataset.jsonl        makine icin
    benchmark/dataset_review.csv   SEN gozden gecir

Elle dogrulama adimi:
    dataset_review.csv'yi LibreOffice/Excel'de ac.
    Kotu sorularin 'keep' hucresini 0 yap, kaydet.
    bench_run.py sadece keep=1 olanlari calistirir.

Neden ground truth guvenilir:
Soru chunk'in KENDISINDEN uretiliyor, yani hangi chunk'in
dogru cevap oldugu tanim geregi biliniyor. Retrieval
metrikleri icin bu yeterli. Sentetik sorularin gercek
kullanici sorularindan kolay olma egilimi var; elle eleme
adimi bunu bir olcude dengeliyor.
"""

import argparse
import csv
import json
import os
import random
import re
import sys

from dotenv import load_dotenv


load_dotenv()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


from app.opensearch.client import (      # noqa: E402
    get_client,
    OPENSEARCH_INDEX
)
from app import glm_client               # noqa: E402


OUT_DIR = os.path.join(BASE, "benchmark")


# Soru ile kaynak metin arasinda kac kelimelik dizi karsilastirilacak
NGRAM_N = int(os.getenv("BENCH_NGRAM_N", "5"))

# Bu oranin ustunde ortusen sorular reddedilir (0.0 = hic kopya yok)
MAX_NGRAM_ORTUSME = float(os.getenv("BENCH_MAX_NGRAM", "0.15"))


SORU_SYSTEM = """Sen bir Türk hukuku uzmanısın ve bir RAG sistemini
test etmek için soru hazırlıyorsun.

Sana bir belge parçası verilecek. Bu parçadan cevaplanabilecek
TEK bir soru yaz.

Kurallar:

1. Soru YALNIZCA verilen metinden cevaplanabilmeli.
2. Soruyu, cevabı bilmeyen bir kullanıcı gibi yaz.
3. Metinden cümle ya da uzun ifade KOPYALAMA. Soruyu tamamen
   kendi kelimelerinle kur; metindeki terimleri eşanlamlılarıyla
   değiştir. Soru ile metin arasında birebir örtüşen 5 kelimelik
   bir dizi bile OLMAMALI.
4. "Bu metinde", "yukarıdaki paragrafta" gibi ifadeler KULLANMA
   — soru tek başına anlamlı olmalı.
5. Metinde madde/kanun numarası varsa soruya dahil et.
6. Türkçe yaz.
7. Tek cümle, soru işaretiyle bitsin.
8. Çok genel ("hukuk nedir") ya da çok dar (tek kelimelik)
   olmasın.
9. Sayfa numarası, içindekiler, modül tanıtımı, telif ya da
   yayın bilgisi hakkında SORU SORMA. Sadece konunun kendisiyle
   ilgili sor.
10. İstenen ZORLUK düzeyine uy:
    - kolay: tek bir tanım ya da tek bir olgu.
    - orta : bir kuralın şartı, istisnası ya da prosedür adımı.
    - zor  : birden fazla kural/şart/istisnanın BİRLİKTE
             uygulanmasını, karşılaştırmayı ya da çok adımlı bir
             çıkarımı gerektirsin (yine YALNIZCA metinden
             cevaplanabilir olmalı). Metin buna izin vermiyorsa
             "orta" üret ve zorluk alanına "orta" yaz.
11. "altin_cevap": sorunun metne dayanan DOĞRU cevabı. 1-4 cümle,
    kendi kelimelerinle, yalnızca metindeki bilgilerle; sayfa
    numarası ya da "metinde" gibi ifadeler kullanma. Değerlendirme
    bu cevaba göre yapılacak.

SADECE şu JSON'u döndür:

{"soru": "...", "altin_cevap": "...", "tip": "kavram|madde|prosedur|tanim", "zorluk": "kolay|orta|zor"}"""


# Zorluk katmanlari (makale: kazanc en zor sorularda; eski veri
# setinde hic "zor" yoktu). Sirayla istenir.
ZORLUK_DONGUSU = ("kolay", "orta", "zor", "orta", "zor")


def temiz(text):
    """Fazla bosluk ve satir sonlarini toparlar."""

    return re.sub(r"\s+", " ", (text or "")).strip()


# ============================================================
# GURULTU FILTRESI
# ============================================================
# PDF'lerin on kapagi, icindekiler, aciklamalar ve kaynakca
# kisimlari RAG kalitesi hakkinda hicbir sey soylemiyor.
# Onceki 58 soruluk uretimde 8 tanesi bu bolumlerden gelmisti
# ("Ikinci ogrenme faaliyetinin basladigi sayfa numarasi
# kactir?" gibi).

BOLUM_GURULTU = re.compile(
    r"para\s*ile\s*satilmaz|icindekiler|aciklamalar|"
    r"kaynak[cç]a|onsoz|telif|^amac$|^giris$|"
    r"modul\s*degerlendirme|olcme\s*ve\s*degerlendirme",
    re.IGNORECASE,
)

METIN_GURULTU = re.compile(
    r"cerceve\s*ogretim\s*program|"
    r"milli\s*egitim\s*bakanl|"
    r"ucretsiz\s*olarak\s*veril|"
    r"para\s*ile\s*satilmaz|"
    r"bu\s*modul[uü]?\s*(ile|alabilmek)|"
    r"\.{8,}",                       # icindekiler nokta dizisi
    re.IGNORECASE,
)


def _sadelestir(metin):
    cevrim = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosucgiosu")
    return (metin or "").translate(cevrim).lower()


def gurultu_mu(source):
    """Chunk on kapak / icindekiler / modul metni mi?"""

    bolum = _sadelestir(source.get("section") or "")
    metin = _sadelestir(source.get("text") or "")

    if bolum and BOLUM_GURULTU.search(bolum):
        return "bolum:" + (source.get("section") or "")[:30]

    if METIN_GURULTU.search(metin):
        return "metin"

    # Sayfa 1-4 arasi genelde kapak/icindekiler
    sayfa = source.get("page")

    if isinstance(sayfa, int) and sayfa <= 4:
        return f"sayfa:{sayfa}"

    return None


# ============================================================
# KOPYALAMA KONTROLU
# ============================================================

def ngram_ortusme(soru, metin, n=5):
    """Sorunun kac n-gram'i kaynak metinde birebir geciyor.

    Sentetik sorularin en buyuk zaafi: soru kaynak chunk'tan
    kelime kelime kopyalanirsa retrieval trivial hale geliyor
    ve Recall@1 yapay olarak yukseliyor. Onceki kosuda bulunan
    19 sorunun 19'u da rank 1'de gelmisti - bu isaretti.

    Doner: 0.0 - 1.0 arasi oran
    """

    def kelimeler(t):
        return _sadelestir(re.sub(r"[^\w\s]", " ", t)).split()

    s = kelimeler(soru)
    m = kelimeler(metin)

    if len(s) < n:
        return 0.0

    metin_ngram = {
        tuple(m[i:i + n]) for i in range(len(m) - n + 1)
    }

    if not metin_ngram:
        return 0.0

    soru_ngram = [
        tuple(s[i:i + n]) for i in range(len(s) - n + 1)
    ]

    ortak = sum(1 for g in soru_ngram if g in metin_ngram)

    return ortak / len(soru_ngram)


def belge_listesi(client):
    """Index'teki belgeleri child chunk sayisiyla birlikte doner."""

    body = {
        "size": 0,
        "query": {
            "bool": {
                "filter": [{"term": {"chunk_type": "child"}}]
            }
        },
        "aggs": {
            "belgeler": {
                "terms": {"field": "document_name", "size": 500}
            }
        },
    }

    response = client.search(index=OPENSEARCH_INDEX, body=body)

    return [
        (kova["key"], kova["doc_count"])
        for kova in response["aggregations"]["belgeler"]["buckets"]
    ]


def belge_coz(belgeler, desen):
    """Kullanicinin verdigi parcayi tam belge adina cevirir.

    Buyuk/kucuk harf ve Turkce karakter duyarsiz eslesme yapar
    ki "ozel hukuk" yazinca "Özel Hukuk Ve Hukuk Usulü.pdf"
    bulunabilsin.
    """

    def sadelestir(metin):
        cevrim = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosucgiosu")
        return metin.translate(cevrim).lower()

    hedef = sadelestir(desen)

    tam = [ad for ad, _ in belgeler if sadelestir(ad) == hedef]

    if tam:
        return tam[0]

    kismi = [ad for ad, _ in belgeler if hedef in sadelestir(ad)]

    if len(kismi) == 1:
        return kismi[0]

    if not kismi:
        raise SystemExit(
            f"'{desen}' ile eslesen belge yok.\n\n"
            "Mevcut belgeler:\n"
            + "\n".join(f"  {ad}  ({n} chunk)" for ad, n in belgeler)
        )

    raise SystemExit(
        f"'{desen}' birden fazla belgeyle eslesti, daha belirgin yaz:\n"
        + "\n".join(f"  {ad}" for ad in kismi)
    )


def chunk_cek(client, hedef, min_uzunluk, seed, belge=None):
    """Index'ten rastgele child chunk ceker.

    belge verilirse sadece o belgeden.
    """

    filtreler = [{"term": {"chunk_type": "child"}}]

    if belge:
        filtreler.append({"term": {"document_name": belge}})

    # function_score + random_score ile ornekleme
    body = {
        "size": hedef * 4,          # elenecekler icin pay
        "_source": [
            "chunk_id", "parent_id", "document_id",
            "document_name", "page", "section", "text",
        ],
        "query": {
            "function_score": {
                "query": {
                    "bool": {"filter": filtreler}
                },
                "random_score": {"seed": seed, "field": "_seq_no"},
            }
        },
    }

    response = client.search(index=OPENSEARCH_INDEX, body=body)

    hits = response["hits"]["hits"]

    secilen = []
    gorulen_metin = set()
    elenen = {"kisa": 0, "tekrar": 0, "gurultu": 0}

    for hit in hits:

        source = hit["_source"]

        metin = temiz(source.get("text"))

        if len(metin) < min_uzunluk:
            elenen["kisa"] += 1
            continue

        sebep = gurultu_mu({**source, "text": metin})

        if sebep:
            elenen["gurultu"] += 1
            continue

        # Neredeyse ayni metinleri atla
        imza = metin[:120].lower()

        if imza in gorulen_metin:
            elenen["tekrar"] += 1
            continue

        gorulen_metin.add(imza)

        secilen.append(source)

        if len(secilen) >= hedef:
            break

    print(
        f"  aday {len(hits)} -> secilen {len(secilen)}  "
        f"(kisa {elenen['kisa']}, gurultu {elenen['gurultu']}, "
        f"tekrar {elenen['tekrar']})"
    )

    return secilen


def parent_metni(client, parent_id):
    """Chunk'in parent metni (zor sorular icin daha genis baglam)."""

    if not parent_id:
        return ""

    try:
        response = client.search(
            index=OPENSEARCH_INDEX,
            body={"size": 1, "_source": ["text"],
                  "query": {"term": {"chunk_id": parent_id}}},
        )
        hits = response["hits"]["hits"]
        return hits[0]["_source"].get("text") or "" if hits else ""
    except Exception:  # noqa: BLE001
        return ""


def soru_uret(chunk, tekrar=False, hedef_zorluk=None, genis_metin=None):
    """GLM ile tek bir soru + altin cevap uretir.
    Basarisizsa (None, hata) doner."""

    metin = temiz(genis_metin or chunk.get("text"))[:2500]

    belge = chunk.get("document_name") or "-"
    sayfa = chunk.get("page")
    bolum = chunk.get("section") or "-"

    kullanici = f"""BELGE: {belge}
SAYFA: {sayfa if sayfa is not None else '-'}
BÖLÜM: {bolum}

METİN:
{metin}

İSTENEN ZORLUK: {hedef_zorluk or "orta"}

Bu metinden cevaplanabilecek bir soru ve altın cevabını yaz."""

    if tekrar:
        kullanici += (
            "\n\nONCEKI DENEMEN METINDEN KELIME KOPYALADI. "
            "Bu sefer tamamen farkli kelimeler kullan, "
            "terimleri esanlamlilariyla degistir."
        )

    ok, obj, error = glm_client.chat_json(
        [
            {"role": "system", "content": SORU_SYSTEM},
            {"role": "user", "content": kullanici},
        ],
        max_tokens=int(os.getenv("GLM_MAX_TOKENS", "4096")),
        temperature=0.7,     # soru cesitliligi icin
    )

    if not ok:
        return None, error

    soru = temiz(obj.get("soru"))

    if len(soru) < 15 or "?" not in soru:
        return None, f"gecersiz soru: {soru[:60]!r}"

    # Kaynak metinden kopyalama kontrolu
    ortusme = ngram_ortusme(soru, metin, n=NGRAM_N)

    if ortusme > MAX_NGRAM_ORTUSME:
        return None, (
            f"kaynaktan kopyalama (%{100*ortusme:.0f} "
            f"{NGRAM_N}-gram ortusme)"
        )

    altin = temiz(obj.get("altin_cevap"))

    if len(altin) < 15:
        return None, "altin_cevap yok ya da cok kisa"

    return {
        "soru": soru,
        "altin_cevap": altin,
        "tip": str(obj.get("tip") or "-")[:20],
        "zorluk": str(obj.get("zorluk") or "-")[:10],
        "ngram_ortusme": round(ortusme, 3),
    }, None


def main():

    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=150,
                        help="uretilecek soru sayisi")
    parser.add_argument("--min-chars", type=int, default=250,
                        help="chunk icin en az karakter")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--doc", default=None,
                        help="sadece bu belgeden uret "
                             "(ad parcasi yeter, orn: 'Ozel Hukuk')")
    parser.add_argument("--list-docs", action="store_true",
                        help="index'teki belgeleri listele ve cik")
    args = parser.parse_args()

    random.seed(args.seed)

    os.makedirs(OUT_DIR, exist_ok=True)

    client = get_client()

    if not client.indices.exists(index=OPENSEARCH_INDEX):
        raise SystemExit(f"'{OPENSEARCH_INDEX}' index'i yok.")

    belgeler = belge_listesi(client)

    # ----------------------------------------------------------
    # --list-docs
    # ----------------------------------------------------------

    if args.list_docs:

        if not belgeler:
            raise SystemExit("Index'te hic belge yok.")

        print("=" * 66)
        print(f"{'BELGE':<48}{'CHUNK':>10}")
        print("=" * 66)

        for ad, sayi in belgeler:
            print(f"{ad:<48}{sayi:>10}")

        print("=" * 66)
        print(f"{'TOPLAM':<48}{sum(n for _, n in belgeler):>10}")
        print()
        print("Tek belgeden uretmek icin:")
        if belgeler:
            ornek = belgeler[0][0].split(".")[0][:20]
            print(f'  python tools/bench_generate.py --doc "{ornek}" --n 100')

        return

    if not glm_client.is_enabled():
        raise SystemExit(
            "GLM yapilandirilmamis. .env icinde GLM_API_URL ve "
            "GLM_MODEL dolu olmali.\n"
            "Once test et: python tools/check_glm.py"
        )

    # ----------------------------------------------------------
    # Belge filtresi
    # ----------------------------------------------------------

    secili_belge = None

    if args.doc:
        secili_belge = belge_coz(belgeler, args.doc)
        mevcut = dict(belgeler).get(secili_belge, 0)
        print(f"Belge      : {secili_belge}")
        print(f"Chunk      : {mevcut}")
    else:
        print(f"Belge      : TUMU ({len(belgeler)} belge)")

    toplam = (
        dict(belgeler).get(secili_belge, 0)
        if secili_belge
        else sum(n for _, n in belgeler)
    )

    if toplam == 0:
        raise SystemExit("Secilen kapsamda hic child chunk yok.")

    if toplam < args.n:
        print()
        print(
            f"UYARI: {args.n} soru istendi ama kapsamda {toplam} "
            f"chunk var.\n"
            f"       Ustelik {args.min_chars} karakterin altindakiler "
            "elenecek,\n"
            "       yani soru sayisi bundan da az olacak."
        )

    print(f"Hedef      : {args.n} soru")
    print()
    print(f"Chunk cekiliyor (min {args.min_chars} karakter)...")

    chunklar = chunk_cek(
        client, args.n, args.min_chars, args.seed, secili_belge
    )

    print(f"{len(chunklar)} uygun chunk secildi.")
    print()

    kayitlar = []
    hatalar = 0

    for index, chunk in enumerate(chunklar, start=1):

        hedef = ZORLUK_DONGUSU[(index - 1) % len(ZORLUK_DONGUSU)]

        # Zor/orta sorular icin parent metni (daha genis baglam)
        genis = (
            parent_metni(client, chunk.get("parent_id"))
            if hedef != "kolay" else None
        )

        sonuc, error = soru_uret(chunk, hedef_zorluk=hedef, genis_metin=genis)

        # Kopyalama yuzunden reddedildiyse bir kez daha dene
        if sonuc is None and error and "kopyalama" in error:
            sonuc, error = soru_uret(
                chunk, tekrar=True, hedef_zorluk=hedef, genis_metin=genis
            )

        if sonuc is None:
            hatalar += 1
            print(f"  [{index}/{len(chunklar)}] atlandi: {error}")
            continue

        kayitlar.append({
            "id": f"q{len(kayitlar) + 1:04d}",
            "soru": sonuc["soru"],
            "altin_cevap": sonuc["altin_cevap"],
            "tip": sonuc["tip"],
            "zorluk": sonuc["zorluk"],
            "beklenen_chunk_id": chunk.get("chunk_id"),
            "beklenen_parent_id": chunk.get("parent_id"),
            "beklenen_belge": chunk.get("document_name"),
            "beklenen_sayfa": chunk.get("page"),
            "beklenen_bolum": chunk.get("section"),
            "kaynak_metin": temiz(chunk.get("text"))[:600],
            "ngram_ortusme": sonuc.get("ngram_ortusme"),
            "keep": 1,
        })

        if index % 10 == 0 or index == len(chunklar):
            print(f"  [{index}/{len(chunklar)}] {len(kayitlar)} soru uretildi")

    if not kayitlar:
        raise SystemExit("Hic soru uretilemedi.")

    # ------------------------------------------------------------
    # JSONL
    # ------------------------------------------------------------

    jsonl_yol = os.path.join(OUT_DIR, "dataset.jsonl")

    with open(jsonl_yol, "w", encoding="utf-8") as f:
        for kayit in kayitlar:
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")

    # ------------------------------------------------------------
    # Gozden gecirme CSV'si
    # ------------------------------------------------------------

    csv_yol = os.path.join(OUT_DIR, "dataset_review.csv")

    with open(csv_yol, "w", encoding="utf-8-sig", newline="") as f:

        writer = csv.DictWriter(
            f,
            fieldnames=[
                "id", "keep", "soru", "altin_cevap", "tip", "zorluk",
                "beklenen_belge", "beklenen_sayfa",
                "beklenen_bolum", "ngram_ortusme",
                "kaynak_metin", "beklenen_chunk_id",
            ],
        )

        writer.writeheader()

        for kayit in kayitlar:
            writer.writerow({
                k: kayit.get(k) for k in writer.fieldnames
            })

    # ------------------------------------------------------------
    # Meta - hangi kapsamda uretildi
    # ------------------------------------------------------------

    kapsanan = sorted({
        k["beklenen_belge"] for k in kayitlar if k.get("beklenen_belge")
    })

    meta = {
        "belge_filtresi": secili_belge,
        "kapsanan_belgeler": kapsanan,
        "soru_sayisi": len(kayitlar),
        "istenen": args.n,
        "min_chars": args.min_chars,
        "seed": args.seed,
        "atlanan": hatalar,
    }

    with open(os.path.join(OUT_DIR, "dataset_meta.json"), "w",
              encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)

    print()
    print("=" * 70)
    print(f"{len(kayitlar)} soru uretildi, {hatalar} atlandi")
    if secili_belge:
        print(f"Kaynak belge: {secili_belge}")
    else:
        print(f"Kapsanan belge: {len(kapsanan)}")
    print("=" * 70)
    print(f"  {jsonl_yol}")
    print(f"  {csv_yol}")
    print()
    print("SIRADAKI ADIM - elle dogrulama:")
    print()
    print("  1. dataset_review.csv'yi LibreOffice/Excel'de ac")
    print("  2. Her soruyu ve altin_cevap'i kaynak_metin ile karsilastir")
    print("  3. Kotu/belirsiz sorularin 'keep' hucresini 0 yap")
    print("  4. Kaydet (CSV olarak)")
    print("  5. python tools/bench_run.py")
    print()
    print("Ipucu: hepsini tek tek okuma. 20-30 tanesini ornekle,")
    print("kalite iyiyse gerisini gec. Amac sistematik bozuk")
    print("sorulari (metne bagimli, cok genel) elemek.")

    # tip/zorluk dagilimi
    print()
    for alan in ("tip", "zorluk"):
        dagilim = {}
        for kayit in kayitlar:
            dagilim[kayit[alan]] = dagilim.get(kayit[alan], 0) + 1
        ozet = ", ".join(
            f"{k}={v}" for k, v in sorted(dagilim.items())
        )
        print(f"  {alan}: {ozet}")


if __name__ == "__main__":
    main()
