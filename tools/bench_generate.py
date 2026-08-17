"""
Benchmark veri seti uretir.

    python tools/bench_generate.py --n 150

Ne yapar:
    1. OpenSearch'ten rastgele child chunk ceker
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


def chunk_cek(client, hedef, min_uzunluk, seed):
    """Index'ten rastgele child chunk ceker."""

    # function_score + random_score ile ornekleme
    body = {
        "size": hedef * 3,          # elenecekler icin pay
        "_source": [
            "chunk_id", "parent_id", "document_id",
            "document_name", "page", "section", "text",
        ],
        "query": {
            "function_score": {
                "query": {
                    "bool": {
                        "filter": [
                            {"term": {"chunk_type": "child"}}
                        ]
                    }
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
    args = parser.parse_args()

    random.seed(args.seed)

    os.makedirs(OUT_DIR, exist_ok=True)

    if not glm_client.is_enabled():
        raise SystemExit(
            "GLM yapilandirilmamis. .env icinde GLM_API_URL ve "
            "GLM_MODEL dolu olmali.\n"
            "Once test et: python tools/check_glm.py"
        )

    client = get_client()

    if not client.indices.exists(index=OPENSEARCH_INDEX):
        raise SystemExit(f"'{OPENSEARCH_INDEX}' index'i yok.")

    toplam = client.count(
        index=OPENSEARCH_INDEX,
        body={"query": {"term": {"chunk_type": "child"}}},
    )["count"]

    print(f"Index'te {toplam} child chunk var.")

    if toplam < args.n:
        print(
            f"UYARI: {args.n} soru istendi ama {toplam} chunk var. "
            f"{toplam} ile devam ediliyor."
        )

    print(f"{args.n} chunk cekiliyor (min {args.min_chars} karakter)...")

    chunklar = chunk_cek(client, args.n, args.min_chars, args.seed)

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

    print()
    print("=" * 70)
    print(f"{len(kayitlar)} soru uretildi, {hatalar} atlandi")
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
