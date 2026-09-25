"""
Mevcut benchmark veri setine ALTIN CEVAP ekler ve gurultulu
sorulari eler.

Neden: ThinkRetrieve makalesi (arXiv:2608.10928) yontemi altin
cevaba gore DOGRULUK ile olcuyor. Eski dataset.jsonl sadece
retrieval icin kurulmustu (beklenen_chunk_id); cevap dogrulugu
olculemiyordu. Yeni uretilen setlerde (tools/bench_generate.py)
altin_cevap zaten var; bu arac eski seti tamamlar.

    python tools/bench_gold.py                  # eksik altin cevaplari uret
    python tools/bench_gold.py --drop-noise     # + kapak/icindekiler sorularini ele
    python tools/bench_gold.py --dry-run        # yazmadan goster
    python tools/bench_gold.py --overwrite      # var olanlari da yeniden uret

Altin cevap soru + kaynak_metin'den (beklenen chunk) GLM ile
uretilir. Mutlaka dataset_review.csv'de GOZDEN GECIRIN: yanlis bir
altin cevap, dogru sistem cevabini "yanlis" gosterir.

Yazmadan once dataset.jsonl ve dataset_review.csv yedeklenir
(.bak.<zaman>).
"""

import argparse
import csv
import importlib.util
import json
import os
import re
import shutil
import sys
import time

from dotenv import load_dotenv


load_dotenv()

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

if BASE not in sys.path:
    sys.path.insert(0, BASE)


from app import glm_client                 # noqa: E402


OUT_DIR = os.path.join(BASE, "benchmark")

CSV_ALANLARI = [
    "id", "keep", "soru", "altin_cevap", "tip", "zorluk",
    "beklenen_belge", "beklenen_sayfa", "beklenen_bolum",
    "ngram_ortusme", "kaynak_metin", "beklenen_chunk_id",
]


ALTIN_SYSTEM = """Sen bir Türk hukuku uzmanısın. Bir RAG sisteminin cevap
doğruluğunu ölçmek için ALTIN CEVAP yazıyorsun.

Sana bir soru ve o sorunun cevabını içeren bir belge parçası verilecek.

Kurallar:
1. Yalnızca verilen metindeki bilgilerle cevap ver.
2. 1-4 cümle; sorunun sorduğu şeye doğrudan cevap ver.
3. Sayfa numarası, "metinde", "belgeye göre" gibi ifadeler kullanma.
4. Metin soruyu cevaplamaya yetmiyorsa "cevaplanabilir": false yaz.

SADECE şu JSON'u döndür:
{"altin_cevap": "...", "cevaplanabilir": true}"""


def _yukle_modul(ad, yol):
    spec = importlib.util.spec_from_file_location(ad, yol)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul


def gurultu_mu(kayit, bg):
    """Kapak, icindekiler, modul tanitimi sorusu mu.

    bench_generate'in filtresi + sadece soru metnine bakan kontrol
    (eski setteki q0001-q0003 gibi).
    """

    metin = bg._sadelestir(
        f"{kayit.get('soru', '')} {kayit.get('kaynak_metin', '')[:300]}"
    ).replace("î", "i")

    if bg.METIN_GURULTU.search(metin):
        return "metin"

    soru = bg._sadelestir(kayit.get("soru", ""))

    if re.search(
        r"sayfa numara|ogrenme faaliyet|modul(u|unu)? (alabilmek|icin)|"
        r"modulun amac|icindekiler",
        soru,
    ):
        return "soru"

    # NOT: bolum adina bakilmiyor. Eski setlerde bolum etiketleri
    # (onceki chunker hatasi) guvenilir degil: "AMAC", "OLCME VE
    # DEGERLENDIRME" altinda gercek hukuk sorulari var.

    return None


def altin_uret(kayit):
    """Doner: (altin_cevap | None, hata | None)"""

    ok, obj, error = glm_client.chat_json(
        [
            {"role": "system", "content": ALTIN_SYSTEM},
            {"role": "user", "content": (
                f"SORU:\n{kayit['soru']}\n\n"
                f"METİN:\n{kayit.get('kaynak_metin', '')}"
            )},
        ],
        temperature=0.0,
    )

    if not ok:
        return None, error

    if obj.get("cevaplanabilir") is False:
        return None, "metin soruyu cevaplamiyor"

    cevap = " ".join(str(obj.get("altin_cevap") or "").split())

    if len(cevap) < 15:
        return None, "altin cevap cok kisa"

    return cevap, None


def csv_keep_oku(yol):

    if not os.path.exists(yol):
        return {}

    with open(yol, encoding="utf-8-sig", newline="") as f:
        return {
            satir["id"]: str(satir.get("keep", "1")).strip()
            not in ("0", "", "false", "False")
            for satir in csv.DictReader(f)
        }


def main():

    parser = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    parser.add_argument("--drop-noise", action="store_true",
                        help="kapak/icindekiler sorularini keep=0 yap")
    parser.add_argument("--overwrite", action="store_true",
                        help="var olan altin cevaplari da yeniden uret")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--rpm", type=float, default=8,
                        help="dakikada en fazla GLM istegi")
    args = parser.parse_args()

    jsonl = os.path.join(OUT_DIR, "dataset.jsonl")
    csv_yol = os.path.join(OUT_DIR, "dataset_review.csv")

    if not os.path.exists(jsonl):
        raise SystemExit(f"{jsonl} yok. Once: python tools/bench_generate.py")

    kayitlar = [
        json.loads(s) for s in open(jsonl, encoding="utf-8") if s.strip()
    ]

    bg = _yukle_modul(
        "bench_generate", os.path.join(BASE, "tools", "bench_generate.py")
    )
    qs = _yukle_modul(
        "qa_seed", os.path.join(BASE, "tools", "qa_seed.py")
    )

    # CSV'deki elle verilmis keep kararlarini koru
    csv_keep = csv_keep_oku(csv_yol)

    for kayit in kayitlar:
        if kayit["id"] in csv_keep:
            kayit["keep"] = 1 if csv_keep[kayit["id"]] else 0

    # ----------------------------------------------------------
    # Gurultu
    # ----------------------------------------------------------

    elenen = []

    if args.drop_noise:
        for kayit in kayitlar:
            sebep = gurultu_mu(kayit, bg)
            if sebep and kayit.get("keep", 1):
                kayit["keep"] = 0
                kayit["elenme_sebebi"] = f"gurultu:{sebep}"
                elenen.append((kayit["id"], kayit["soru"][:70]))

    print(f"{len(kayitlar)} soru; gurultu olarak elenen: {len(elenen)}")
    for kid, soru in elenen:
        print(f"  - {kid}  {soru}")

    # ----------------------------------------------------------
    # Altin cevap
    # ----------------------------------------------------------

    hedef = [
        k for k in kayitlar
        if k.get("keep", 1) and (args.overwrite or not k.get("altin_cevap"))
    ]

    print(f"Altin cevap uretilecek: {len(hedef)}")

    if hedef and not glm_client.is_enabled() and not args.dry_run:
        raise SystemExit("GLM yapilandirilmamis (GLM_API_URL / GLM_MODEL).")

    glm_client.GLM_RATE_LIMIT_WAIT = 90
    yavas = qs.Yavaslatici(args.rpm)

    uretilen = 0
    basarisiz = 0

    try:

        for index, kayit in enumerate(hedef, start=1):

            if args.dry_run:
                continue

            yavas.bekle()
            cevap, hata = altin_uret(kayit)
            yavas.sonuc(hata)

            if hata:
                basarisiz += 1
                if "cevaplamiyor" in hata:
                    kayit["keep"] = 0
                    kayit["elenme_sebebi"] = "altin:cevaplanamiyor"
                print(f"  [{index}/{len(hedef)}] {kayit['id']} - {hata}")
                continue

            kayit["altin_cevap"] = cevap
            uretilen += 1

            print(f"  [{index}/{len(hedef)}] {kayit['id']} + {cevap[:80]}")

    except (qs.HizSiniri, KeyboardInterrupt) as exc:
        print(f"\n{exc}\nUretilenler kaydediliyor...")

    if args.dry_run:
        print("\n(dry-run) Hicbir sey yazilmadi.")
        return

    # ----------------------------------------------------------
    # Yaz (once yedek)
    # ----------------------------------------------------------

    zaman = int(time.time())

    for yol in (jsonl, csv_yol):
        if os.path.exists(yol):
            shutil.copy2(yol, f"{yol}.bak.{zaman}")

    with open(jsonl, "w", encoding="utf-8") as f:
        for kayit in kayitlar:
            f.write(json.dumps(kayit, ensure_ascii=False) + "\n")

    with open(csv_yol, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_ALANLARI)
        writer.writeheader()
        for kayit in kayitlar:
            writer.writerow({k: kayit.get(k) for k in CSV_ALANLARI})

    altinli = sum(1 for k in kayitlar if k.get("keep", 1) and k.get("altin_cevap"))
    aktif = sum(1 for k in kayitlar if k.get("keep", 1))

    print()
    print(f"Uretilen: {uretilen}  basarisiz: {basarisiz}")
    print(f"Aktif soru: {aktif}, altin cevabi olan: {altinli}")
    print(f"Yedek: *.bak.{zaman}")
    print()
    print("SIRADAKI: dataset_review.csv'de altin_cevap sutununu gozden")
    print("gecir (20-30 ornek yeter); yanlislari duzelt ya da keep=0 yap.")


if __name__ == "__main__":
    main()
