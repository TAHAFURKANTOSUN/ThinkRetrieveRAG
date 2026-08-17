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


SORU_SYSTEM = """Sen bir Türk hukuku uzmanısın ve bir RAG sistemini
test etmek için soru hazırlıyorsun.

Sana bir belge parçası verilecek. Bu parçadan cevaplanabilecek
TEK bir soru yaz.

Kurallar:

1. Soru YALNIZCA verilen metinden cevaplanabilmeli.
2. Soruyu, cevabı bilmeyen bir kullanıcı gibi yaz.
3. Metindeki cümleleri kopyalama; kendi kelimelerinle sor.
4. "Bu metinde", "yukarıdaki paragrafta" gibi ifadeler KULLANMA
   — soru tek başına anlamlı olmalı.
5. Metinde madde/kanun numarası varsa soruya dahil et.
6. Türkçe yaz.
7. Tek cümle, soru işaretiyle bitsin.
8. Çok genel ("hukuk nedir") ya da çok dar (tek kelimelik)
   olmasın.

SADECE şu JSON'u döndür:

{"soru": "...", "tip": "kavram|madde|prosedur|tanim", "zorluk": "kolay|orta|zor"}"""


def temiz(text):
    """Fazla bosluk ve satir sonlarini toparlar."""

    return re.sub(r"\s+", " ", (text or "")).strip()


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

    for hit in hits:

        source = hit["_source"]

        metin = temiz(source.get("text"))

        if len(metin) < min_uzunluk:
            continue

        # Neredeyse ayni metinleri atla
        imza = metin[:120].lower()

        if imza in gorulen_metin:
            continue

        gorulen_metin.add(imza)

        secilen.append(source)

        if len(secilen) >= hedef:
            break

    return secilen


def soru_uret(chunk):
    """GLM ile tek bir soru uretir. Basarisizsa None doner."""

    metin = temiz(chunk.get("text"))[:2500]

    belge = chunk.get("document_name") or "-"
    sayfa = chunk.get("page")
    bolum = chunk.get("section") or "-"

    kullanici = f"""BELGE: {belge}
SAYFA: {sayfa if sayfa is not None else '-'}
BÖLÜM: {bolum}

METİN:
{metin}

Bu metinden cevaplanabilecek bir soru yaz."""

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

    return {
        "soru": soru,
        "tip": str(obj.get("tip") or "-")[:20],
        "zorluk": str(obj.get("zorluk") or "-")[:10],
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

        sonuc, error = soru_uret(chunk)

        if sonuc is None:
            hatalar += 1
            print(f"  [{index}/{len(chunklar)}] atlandi: {error}")
            continue

        kayitlar.append({
            "id": f"q{len(kayitlar) + 1:04d}",
            "soru": sonuc["soru"],
            "tip": sonuc["tip"],
            "zorluk": sonuc["zorluk"],
            "beklenen_chunk_id": chunk.get("chunk_id"),
            "beklenen_parent_id": chunk.get("parent_id"),
            "beklenen_belge": chunk.get("document_name"),
            "beklenen_sayfa": chunk.get("page"),
            "beklenen_bolum": chunk.get("section"),
            "kaynak_metin": temiz(chunk.get("text"))[:600],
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
                "id", "keep", "soru", "tip", "zorluk",
                "beklenen_belge", "beklenen_sayfa",
                "beklenen_bolum", "kaynak_metin",
                "beklenen_chunk_id",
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
    print("  2. Her soruyu kaynak_metin ile karsilastir")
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
