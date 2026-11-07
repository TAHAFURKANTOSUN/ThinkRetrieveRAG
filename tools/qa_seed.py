"""
Soru-cevap hafizasini (app/qa_memory.py) tohumlar.

Canli sohbette GLM'in PASS verdigi cevaplar hafizaya kendiliginden
ekleniyor; ama hafiza bos baslarsa uzun sure hic ornek bulunmaz ve
"ara cevap -> ornekle son cevap" adimi hic calismaz. Bu arac
baslangic orneklerini uretir.

Iki kaynak:

1) Belgelerden uretim (varsayilan)
   Index'ten rastgele child chunk secilir (bench_generate.py'nin
   gurultu filtresiyle), ait oldugu parent metni context yapilir.
   GLM bu metinden bir soru + cevap yazar; cevap ayni context'e
   karsi GLM dogrulamasindan PASS almazsa EKLENMEZ.

       python tools/qa_seed.py --n 50
       python tools/qa_seed.py --n 30 --doc "ozel hukuk"

   --pipeline ile cevabi GLM degil GERCEK sistem yazar
   (retrieval + T1 + GLM dogrulama). Cok daha yavas (T1 ~60 sn/soru)
   ama ornekler T1'in kendi uslubunda olur.

2) Eski benchmark kosulari
   benchmark/results.jsonl* icinde verdict=PASS olan cevaplar.

       python tools/qa_seed.py --from-bench

   DIKKAT: bu sorular benchmark veri setinden geliyor. Cevap
   kalitesi olculurken sizinti olmasin diye .env'de
   QA_EXCLUDE_SOURCES=benchmark ile aramadan dislanabilir.

Durum:
    python -m app.qa_memory                 kayit sayilari
    python -m app.qa_memory "bir soru"      en yakin ornekler + skor
"""

import argparse
import glob
import importlib.util
import json
import os
import sys
import time

from dotenv import load_dotenv


load_dotenv()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


from app import glm_client                 # noqa: E402
from app import qa_memory                  # noqa: E402
from app import verifier                   # noqa: E402


def _qa_decontam():
    yol = os.path.join(BASE, "tools", "qa_decontam.py")
    spec = importlib.util.spec_from_file_location("tools_qa_decontam", yol)
    modul = importlib.util.module_from_spec(spec)
    sys.modules["tools_qa_decontam"] = modul
    spec.loader.exec_module(modul)
    return modul


def _bench_generate():
    """tools/bench_generate.py yardimcilarini (chunk secimi, gurultu
    filtresi) tekrar yazmadan kullan."""

    yol = os.path.join(BASE, "tools", "bench_generate.py")
    spec = importlib.util.spec_from_file_location("bench_generate", yol)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)

    return modul


# ============================================================
# 1) BELGELERDEN URETIM
# ============================================================

QA_SYSTEM = """Sen bir Türk hukuku uzmanısın. Bir RAG sohbet sistemine
örnek soru-cevap çiftleri hazırlıyorsun. Bu örnekler, sistemin benzer
soruları nasıl yapılandırarak cevaplaması gerektiğini gösterecek.

Sana bir belge parçası verilecek. Bu parçadan cevaplanabilecek TEK
bir soru ve onun cevabını yaz.

Soru kuralları:
1. Soru YALNIZCA verilen metinden cevaplanabilmeli.
2. Gerçek bir kullanıcı gibi, kendi kelimelerinle sor; metinden
   uzun ifade kopyalama.
3. "Bu metinde" gibi ifadeler kullanma; soru tek başına anlamlı olsun.
4. İçindekiler, sayfa numarası, telif, modül tanıtımı hakkında sorma.

Cevap kuralları (cevap bir ÇÖZÜM YOLU olmalı; ThinkRetrieve makalesindeki
adım adım çözümlü örneklerin karşılığı):
1. YALNIZCA verilen metne dayan; metinde olmayan hiçbir bilgi ekleme.
2. Şu adımları kısa kısa yaz:
   İlgili hüküm: (hangi kural/kavram uygulanıyor)
   Şartlar: (uygulanması için gerekenler, istisnalar)
   Uygulama: (soruya nasıl uygulanıyor)
   Sonuç: (sorunun cevabı, 1-2 cümle)
3. Sayfa numarası, "KAYNAK 1", belge adı gibi atıflar YAZMA; örnek
   başka sorularda yöntem rehberi olarak kullanılacak.
4. Türkçe, açık; toplam 4-8 cümle.

SADECE şu JSON'u döndür:
{"soru": "...", "cevap": "..."}"""


def context_metni(parent):
    """main.build_context ile ayni bicim (tek kaynak)."""

    return (
        "[KAYNAK 1]\n\n"
        f"Belge: {parent.get('document_name') or '-'}\n"
        f"Sayfa: {parent.get('page') if parent.get('page') is not None else '-'}\n"
        f"Bölüm: {parent.get('section') or '-'}\n\n"
        f"İçerik:\n{parent.get('text') or ''}"
    )


def parent_getir(client, index, parent_id):

    response = client.search(
        index=index,
        body={
            "size": 1,
            "query": {"term": {"chunk_id": parent_id}},
        },
    )

    hits = response["hits"]["hits"]

    return hits[0]["_source"] if hits else None


def glm_soru_cevap(context):

    ok, obj, error = glm_client.chat_json(
        [
            {"role": "system", "content": QA_SYSTEM},
            {"role": "user", "content": (
                f"{context[:6000]}\n\n"
                "Bu metinden bir soru ve cevabını yaz."
            )},
        ],
        temperature=0.5,
    )

    if not ok:
        return None, None, error

    soru = " ".join(str(obj.get("soru") or "").split())
    cevap = str(obj.get("cevap") or "").strip()

    if len(soru) < 15 or "?" not in soru:
        return None, None, f"gecersiz soru: {soru[:60]!r}"

    if len(cevap) < 40:
        return None, None, "cevap cok kisa"

    return soru, cevap, None


def pipeline_cevap(soru, top_k=5):
    """Gercek sistem: retrieval + T1 (ornek hafizasi KULLANILMAZ,
    dongusel beslenme olmasin)."""

    from app.main import prepare_query, judge_sources  # noqa: E402
    from app.t1_client_streaming import chat_with_t1, T1Error  # noqa: E402

    messages, sources, parents, context = prepare_query(soru, top_k)

    if messages is None:
        return None, None, None, "context yok"

    try:
        cevap = chat_with_t1(messages=messages, temperature=0.2)["content"]
    except T1Error as exc:
        return None, None, None, f"T1: {exc}"[:160]

    return cevap, context, judge_sources(sources, parents), None


# ============================================================
# HIZ SINIRI
# ============================================================
# OpenRouter ":free" modeller: 20 istek/dk, 50 istek/gun (10$
# kredi yuklenirse 1000/gun). Her ornek 2 GLM cagrisi (uretim +
# dogrulama). Eskiden araç istekleri art arda atiyordu ve 429'da
# 1.5 sn sonra tekrar deniyordu: 90 adayin hepsi 429 ile yandi.

class HizSiniri(SystemExit):
    pass


class Yavaslatici:

    def __init__(self, rpm, max_ardisik=3):
        self.aralik = 60.0 / rpm if rpm > 0 else 0.0
        self.son = 0.0
        self.ardisik = 0
        self.max_ardisik = max_ardisik

    def bekle(self):
        """Iki GLM istegi arasinda en az 60/rpm saniye."""

        kalan = self.son + self.aralik - time.time()

        if kalan > 0:
            time.sleep(kalan)

        self.son = time.time()

    def sonuc(self, hata):
        """Her GLM cagrisindan sonra. 429 zincirinde durdurur."""

        if not (hata or "").startswith("rate_limited"):
            self.ardisik = 0
            return

        self.ardisik += 1

        bilgi = dict(glm_client.last_rate_limit)

        if bilgi.get("scope") == "day":
            raise HizSiniri(
                "\nDURDU: modelin GUNLUK kotasi doldu "
                f"({bilgi.get('message')}).\n"
                "Secenekler: yarin tekrar calistir, OpenRouter'a 10$ "
                "kredi yukle (1000 istek/gun), ya da .env'de GLM_MODEL "
                "/ GLM_API_URL'i baska bir servise cevir.\n"
                "Kota gerektirmeyen: python tools/qa_seed.py --from-bench"
            )

        if self.ardisik >= self.max_ardisik:
            raise HizSiniri(
                f"\nDURDU: art arda {self.ardisik} hiz siniri hatasi "
                f"({bilgi.get('scope')}: {bilgi.get('message')}).\n"
                "Saglayici su an yogun. Birkac dakika sonra --rpm'i "
                "dusurerek tekrar dene (ornegin --rpm 4). Eklenenler "
                "korunur; ayni soru tekrar eklenmez."
            )


def belgelerden_uret(args):

    if not glm_client.is_enabled():
        raise SystemExit(
            "GLM yapilandirilmamis (GLM_API_URL / GLM_MODEL). Soru "
            "uretimi ve PASS kontrolu GLM gerektiriyor."
        )

    bg = _bench_generate()

    from app.opensearch.client import get_client, OPENSEARCH_INDEX

    client = get_client()

    belgeler = bg.belge_listesi(client)

    if not belgeler:
        raise SystemExit("Index'te belge yok.")

    secili = bg.belge_coz(belgeler, args.doc) if args.doc else None

    print(f"Belge : {secili or 'TUMU'}")
    print(f"Hedef : {args.n} ornek  (mod: "
          f"{'pipeline' if args.pipeline else 'glm'})\n")

    adaylar = bg.chunk_cek(
        client, args.n * 3, args.min_chars, args.seed, belge=secili
    )

    # 429 gelirse saglayicinin soyledigi sure kadar (en fazla
    # --max-wait) bekleyip bir kez tekrar dene. Canli sohbette bu
    # 0; orada kullaniciyi bekletmek yerine dogrulama atlaniyor.
    glm_client.GLM_RATE_LIMIT_WAIT = args.max_wait

    yavas = Yavaslatici(args.rpm)

    # Makale: ornek bankasi degerlendirme setinden arindirilir
    # (tam eslesme + QA-QA kosinus > 0.90). Burada uretim sirasinda.
    DekontaminasyonFiltresi = _qa_decontam().DekontaminasyonFiltresi

    dekon = DekontaminasyonFiltresi()

    print(f"Dekontaminasyon: {len(dekon.kayitlar)} degerlendirme sorusuna "
          f"> {dekon.esik} benzeyen ornek eklenmez; sorularin altin "
          f"pasajlarindan ({len(dekon.altin_parentlar)} parent) ornek "
          f"uretilmez.\n")

    print(f"Hiz   : en fazla {args.rpm} GLM istegi/dk "
          f"(~{args.rpm / 2:.0f} ornek/dk)\n")

    eklenen = 0
    sayac = {"uretim": 0, "dogrulama": 0, "ekleme": 0, "tekrar_parent": 0,
             "sizinti": 0, "altin_pasaj": 0, "zaten_var": 0}
    gorulen_parent = set()

    for index, chunk in enumerate(adaylar, start=1):

        if eklenen >= args.n:
            break

        parent_id = chunk.get("parent_id")

        # Degerlendirme sorularinin cevabini tasiyan pasajdan ornek
        # uretme: retrieval o pasaji kacirdiginda tr/sicl cevabi
        # ornekten alabiliyordu (soru metni farkli oldugu icin
        # benzerlik filtresi bunu yakalamaz).
        if (
            parent_id in dekon.altin_parentlar
            or chunk.get("chunk_id") in dekon.altin_chunklar
        ):
            sayac["altin_pasaj"] += 1
            continue

        # Ayni parent'tan tek ornek: cesitlilik
        if parent_id in gorulen_parent:
            sayac["tekrar_parent"] += 1
            continue

        gorulen_parent.add(parent_id)

        parent = parent_getir(client, OPENSEARCH_INDEX, parent_id) or chunk

        context = context_metni(parent)

        yavas.bekle()

        soru, cevap, hata = glm_soru_cevap(context)

        yavas.sonuc(hata)

        if hata:
            sayac["uretim"] += 1
            print(f"  [{index}] - uretim: {hata}")
            continue

        kaynaklar = [{"document": parent.get("document_name"),
                      "page": parent.get("page"),
                      "section": parent.get("section")}]

        if args.pipeline:

            cevap, context, kaynaklar, hata = pipeline_cevap(soru)

            if hata:
                sayac["uretim"] += 1
                print(f"  [{index}] - pipeline: {hata}")
                continue

        temiz, benzerlik, yakin = dekon.kontrol(soru, cevap)

        if not temiz:
            sayac["sizinti"] += 1
            print(f"  [{index}] - sizinti: {yakin} ile benzerlik {benzerlik}")
            continue

        yavas.bekle()

        dogrulama = verifier.verify_answer(soru, context, cevap, kaynaklar)

        yavas.sonuc(dogrulama.get("error"))

        guven = dogrulama.get("confidence")

        if not (
            dogrulama.get("verifier_status") == "ok"
            and dogrulama.get("verdict") == "PASS"
            and guven is not None
            and guven >= qa_memory.QA_STORE_MIN_CONFIDENCE
        ):
            sayac["dogrulama"] += 1
            print(f"  [{index}] - dogrulama: "
                  f"{dogrulama.get('verdict') or dogrulama.get('verifier_status')}"
                  f" guven={guven}")
            continue

        if args.dry_run:
            eklenen += 1
            print(f"  [{index}] + (dry-run) {soru[:80]}")
            continue

        ok, detay = qa_memory.add_example(
            soru,
            cevap,
            source=qa_memory.SOURCE_GENERATED,
            documents=[parent.get("document_name")],
            verdict="PASS",
            confidence=guven,
            # Elle duzeltilmis / onayli ayni soruyu ezme
            preserve_existing=True,
        )

        if not ok and detay == "exists":
            sayac["zaten_var"] += 1
            print(f"  [{index}] - zaten var: {soru[:70]}")
            continue

        if not ok:
            sayac["ekleme"] += 1
            print(f"  [{index}] - ekleme: {detay}")
            continue

        eklenen += 1
        print(f"  [{index}] + {soru[:90]}")

    print(f"\nEklenen: {eklenen}   elenen: {sayac}")

    if eklenen < args.n:
        print("Hedefe ulasilamadi; --n'i ya da --seed'i degistirip "
              "tekrar calistirabilirsin (hafizada zaten olan soru "
              "atlanir).")


# ============================================================
# 2) BENCHMARK KOSULARINDAN
# ============================================================

def benchmarktan(args):

    print(
        "UYARI: Bu sorular benchmark/dataset.jsonl'dan geliyor. Ornek\n"
        "bankasinda durduklari surece cevap dogrulugu olcumu SIZINTILI\n"
        "olur (ThinkRetrieve makalesi: banka degerlendirme setinden\n"
        "arindirilmali). Olcumden once:\n"
        "  python tools/qa_decontam.py --drop-source benchmark --apply\n"
    )

    dosyalar = sorted(
        glob.glob(os.path.join(BASE, "benchmark", "results.jsonl*")),
        key=os.path.getmtime,
    )

    # Ayni soru birden fazla kosuda varsa EN YENI PASS kalir
    secilen = {}

    for yol in dosyalar:

        with open(yol, encoding="utf-8") as f:

            for satir in f:

                satir = satir.strip()

                if not satir:
                    continue

                try:
                    kayit = json.loads(satir)
                except json.JSONDecodeError:
                    continue

                guven = kayit.get("confidence")

                if (
                    kayit.get("verdict") == "PASS"
                    and kayit.get("cevap")
                    and kayit.get("soru")
                    and (guven is None
                         or guven >= qa_memory.QA_STORE_MIN_CONFIDENCE)
                ):
                    secilen[qa_memory.qa_id_for(kayit["soru"])] = kayit

    # Kapak / icindekiler / modul tanitimi sorulari ornek olarak
    # ise yaramaz (bench_generate'in gurultu filtresi).
    bg = _bench_generate()

    gurultulu = [
        anahtar for anahtar, kayit in secilen.items()
        if bg.METIN_GURULTU.search(
            qa_memory.normalize_question(f"{kayit['soru']} {kayit['cevap']}")
        )
    ]

    for anahtar in gurultulu:
        del secilen[anahtar]

    print(f"{len(dosyalar)} dosya, {len(secilen)} benzersiz PASS cevap "
          f"({len(gurultulu)} gurultulu elendi).")

    eklenen = 0

    for kayit in secilen.values():

        if args.dry_run:
            print(f"  (dry-run) {kayit['soru'][:90]}")
            eklenen += 1
            continue

        ok, detay = qa_memory.add_example(
            kayit["soru"],
            kayit["cevap"],
            source=qa_memory.SOURCE_BENCHMARK,
            documents=[kayit.get("beklenen_belge")],
            verdict="PASS",
            confidence=kayit.get("confidence"),
        )

        if ok:
            eklenen += 1
        else:
            print(f"  - {detay}: {kayit['soru'][:60]}")

    print(f"Eklenen: {eklenen}")


def main():

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])

    parser.add_argument("--from-bench", action="store_true",
                        help="benchmark sonuclarindaki PASS cevaplari ekle")
    parser.add_argument("--n", type=int, default=30,
                        help="belgelerden uretilecek ornek sayisi")
    parser.add_argument("--doc", default=None,
                        help="sadece bu belgeden (ad parcasi yeterli)")
    parser.add_argument("--pipeline", action="store_true",
                        help="cevabi gercek sistem (T1) yazsin")
    parser.add_argument("--min-chars", type=int, default=250)
    parser.add_argument("--seed", type=int, default=int(time.time()) % 10000)
    parser.add_argument("--rpm", type=float, default=8,
                        help="dakikada en fazla GLM istegi (OpenRouter "
                             "free: 20; guvenli: 8)")
    parser.add_argument("--max-wait", type=float, default=90,
                        help="429'da en fazla kac sn beklenip tekrar denensin")
    parser.add_argument("--dry-run", action="store_true",
                        help="ekleme yapmadan goster")

    args = parser.parse_args()

    try:
        if args.from_bench:
            benchmarktan(args)
        else:
            belgelerden_uret(args)
    except HizSiniri as exc:
        print(exc)
    except KeyboardInterrupt:
        print("\nKullanici durdurdu. Eklenenler korunuyor.")

    qa_memory.refresh()

    print()
    print(json.dumps(qa_memory.stats(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
