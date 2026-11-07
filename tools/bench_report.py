"""
Benchmark sonuclarindan tek dosyalik HTML rapor uretir.

    python tools/bench_report.py

Girdi : benchmark/summary.json, benchmark/results.jsonl
Cikti : benchmark/report.html

Rapor kendi kendine yeter (harici CSS/JS yok), acik/koyu tema
destekler ve her grafigin altinda tablo gorunumu vardir.
"""

import html
import json
import os
import sys


BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(BASE, "benchmark")

TOOLS = os.path.dirname(os.path.abspath(__file__))

if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import bench_data                          # noqa: E402


# ============================================================
# RENKLER  (dogrulanmis palet - references/palette.md)
# ============================================================

LIGHT = {
    "surface": "#fcfcfb",
    "plane": "#f9f9f7",
    "ink": "#0b0b0b",
    "ink2": "#52514e",
    "muted": "#898781",
    "grid": "#e1e0d9",
    "axis": "#c3c2b7",
    "border": "rgba(11,11,11,0.10)",
    "series1": "#2a78d6",
    "good": "#0ca30c",
    "warning": "#fab219",
    "critical": "#d03b3b",
}

DARK = {
    "surface": "#1a1a19",
    "plane": "#0d0d0d",
    "ink": "#ffffff",
    "ink2": "#c3c2b7",
    "muted": "#898781",
    "grid": "#2c2c2a",
    "axis": "#383835",
    "border": "rgba(255,255,255,0.10)",
    "series1": "#3987e5",
    "good": "#0ca30c",
    "warning": "#fab219",
    "critical": "#d03b3b",
}


def esc(text):
    return html.escape(str(text if text is not None else ""))


# ============================================================
# SVG PARCALARI
# ============================================================

def dikey_bar(veri, genislik=520, yukseklik=230, birim="%",
              tavan=None, renk_var="--series-1"):
    """veri: [(etiket, deger, renk_degiskeni|None), ...]

    4px yuvarlatilmis ust uc, taban cizgisine oturur,
    her barin uzerinde dogrudan etiket.
    """

    if not veri:
        return "<p class='bos'>veri yok</p>"

    sol, sag, ust, alt = 44, 12, 26, 34
    plot_g = genislik - sol - sag
    plot_y = yukseklik - ust - alt

    if tavan is None:
        # otomatik: en buyuk degerin uzerine pay birak
        tavan = (max((d for _, d, *_ in veri), default=1) or 1) * 1.15
    # tavan acikca verildiyse (orn. yuzde icin 100) aynen kullan

    n = len(veri)
    adim = plot_g / n
    bar_g = min(adim * 0.6, 62)

    parcalar = []

    # ---- grid ----
    for oran in (0, 0.25, 0.5, 0.75, 1.0):
        y = ust + plot_y * (1 - oran)
        deger = tavan * oran
        parcalar.append(
            f'<line x1="{sol}" y1="{y:.1f}" x2="{genislik - sag}" '
            f'y2="{y:.1f}" stroke="var(--grid)" stroke-width="1"/>'
        )
        parcalar.append(
            f'<text x="{sol - 8}" y="{y + 4:.1f}" text-anchor="end" '
            f'class="tick">{deger:.0f}</text>'
        )

    # ---- barlar ----
    for i, kayit in enumerate(veri):

        etiket, deger = kayit[0], kayit[1]
        ozel = kayit[2] if len(kayit) > 2 else None

        h = (deger / tavan) * plot_y if tavan else 0
        x = sol + adim * i + (adim - bar_g) / 2
        y = ust + plot_y - h

        dolgu = f"var({ozel or renk_var})"

        parcalar.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_g:.1f}" '
            f'height="{max(h, 1):.1f}" rx="4" fill="{dolgu}" '
            f'class="bar" data-tip="{esc(etiket)}: {deger}{birim}"/>'
        )

        parcalar.append(
            f'<text x="{x + bar_g / 2:.1f}" y="{y - 7:.1f}" '
            f'text-anchor="middle" class="deger">{deger}{birim}</text>'
        )

        parcalar.append(
            f'<text x="{x + bar_g / 2:.1f}" y="{yukseklik - 12}" '
            f'text-anchor="middle" class="etiket">{esc(etiket)}</text>'
        )

    # taban
    parcalar.append(
        f'<line x1="{sol}" y1="{ust + plot_y}" x2="{genislik - sag}" '
        f'y2="{ust + plot_y}" stroke="var(--axis)" stroke-width="1"/>'
    )

    return (
        f'<svg viewBox="0 0 {genislik} {yukseklik}" '
        f'role="img" class="chart">{"".join(parcalar)}</svg>'
    )


def yatay_bar_p50_p95(veri, genislik=520, satir_y=30,
                      birim="s", ondalik=2):
    """veri: [(asama, p50, p95), ...]"""

    if not veri:
        return "<p class='bos'>veri yok</p>"

    sol, sag, ust = 118, 58, 8
    yukseklik = ust + satir_y * len(veri) + 10
    plot_g = genislik - sol - sag

    tavan = max((p95 for _, _, p95 in veri), default=1) or 1
    tavan *= 1.12

    parcalar = []

    for i, (ad, p50, p95) in enumerate(veri):

        y = ust + satir_y * i
        bar_y = y + 7
        bar_h = 14

        w50 = (p50 / tavan) * plot_g
        x95 = sol + (p95 / tavan) * plot_g

        parcalar.append(
            f'<text x="{sol - 10}" y="{bar_y + 11}" text-anchor="end" '
            f'class="etiket">{esc(ad)}</text>'
        )

        parcalar.append(
            f'<rect x="{sol}" y="{bar_y}" width="{max(w50, 2):.1f}" '
            f'height="{bar_h}" rx="4" fill="var(--series-1)" class="bar" '
            f'data-tip="{esc(ad)} — p50 {p50:.{ondalik}f}{birim} · '
            f'p95 {p95:.{ondalik}f}{birim}"/>'
        )

        # p95 isareti: ince dikey cizgi + 2px yuzey halkasi
        parcalar.append(
            f'<line x1="{x95:.1f}" y1="{bar_y - 3}" x2="{x95:.1f}" '
            f'y2="{bar_y + bar_h + 3}" stroke="var(--surface-1)" '
            f'stroke-width="4"/>'
        )
        parcalar.append(
            f'<line x1="{x95:.1f}" y1="{bar_y - 3}" x2="{x95:.1f}" '
            f'y2="{bar_y + bar_h + 3}" stroke="var(--text-secondary)" '
            f'stroke-width="2"/>'
        )

        parcalar.append(
            f'<text x="{genislik - sag + 8}" y="{bar_y + 11}" '
            f'class="deger">{p50:.{ondalik}f}{birim}</text>'
        )

    return (
        f'<svg viewBox="0 0 {genislik} {yukseklik}" role="img" '
        f'class="chart">{"".join(parcalar)}</svg>'
    )


def yigin_bar(veri, genislik=520, yukseklik=54):
    """veri: [(etiket, yuzde, renk_degiskeni, ikon), ...]"""

    toplam = sum(d for _, d, *_ in veri)

    if toplam <= 0:
        return "<p class='bos'>veri yok</p>"

    parcalar = []
    x = 0.0
    bosluk = 2      # 2px yuzey araligi

    for etiket, deger, renk, ikon in veri:

        if deger <= 0:
            continue

        w = (deger / toplam) * genislik

        parcalar.append(
            f'<rect x="{x:.1f}" y="8" width="{max(w - bosluk, 1):.1f}" '
            f'height="26" rx="4" fill="var({renk})" class="bar" '
            f'data-tip="{ikon} {esc(etiket)}: %{deger}"/>'
        )

        if w > 58:
            parcalar.append(
                f'<text x="{x + (w - bosluk) / 2:.1f}" y="26" '
                f'text-anchor="middle" class="yigin-deger">%{deger}</text>'
            )

        x += w

    return (
        f'<svg viewBox="0 0 {genislik} {yukseklik}" role="img" '
        f'class="chart">{"".join(parcalar)}</svg>'
    )


# ============================================================
# RAPOR
# ============================================================

def stat(deger, etiket, alt=""):
    return f"""<div class="stat">
      <div class="stat-deger">{esc(deger)}</div>
      <div class="stat-etiket">{esc(etiket)}</div>
      {f'<div class="stat-alt">{esc(alt)}</div>' if alt else ''}
    </div>"""


def saglik_seridi(ozet):
    """C1: olculen sistem amaclanan sistem miydi?

    Rerank ya da BM25 sessizce geri dustuyse asagidaki butun
    recall/MRR sayilari baska bir sistemi tarif ediyor demektir.
    Rapordaki ILK gorunen sey bu olmali.
    """

    saglik = ozet.get("saglik") or {}

    sorunlar = []

    for anahtar, etiket in (
        ("rerank_calisti", "Rerank"),
        ("bm25_calisti", "BM25"),
    ):
        deger = saglik.get(anahtar)

        if deger is not None and deger < 95.0:
            sorunlar.append(
                f"{etiket} sorularin yalnizca %{deger}'inde calisti"
            )

    if ozet.get("hata_retrieval"):
        sorunlar.append(
            f"{ozet['hata_retrieval']} soruda retrieval coktu"
        )

    if len(ozet.get("yapilandirma_imzalari") or {}) > 1:
        sorunlar.append(
            "sonuclar birden fazla yapilandirmadan geliyor"
        )

    if not sorunlar:

        parcalar = []

        for anahtar, etiket in (
            ("rerank_calisti", "Rerank"),
            ("bm25_calisti", "BM25"),
        ):
            deger = saglik.get(anahtar)
            if deger is not None:
                parcalar.append(f"{etiket} %{deger}")

        if not parcalar:
            return ""

        return (
            '<div class="saglik saglik-ok">'
            "<strong>Olcum saglikli.</strong> "
            + esc(" · ".join(parcalar))
            + " · rerank ve BM25 beklendigi gibi calisti."
            "</div>"
        )

    return (
        '<div class="saglik saglik-uyari">'
        "<strong>DIKKAT — asagidaki sayilar amaclanan sistemi "
        "tarif etmiyor olabilir.</strong><ul>"
        + "".join(f"<li>{esc(x)}</li>" for x in sorunlar)
        + "</ul></div>"
    )


def tablo(basliklar, satirlar, sinif=""):

    bas = "".join(f"<th>{esc(b)}</th>" for b in basliklar)

    govde = "".join(
        "<tr>" + "".join(f"<td>{esc(h)}</td>" for h in satir) + "</tr>"
        for satir in satirlar
    )

    return (
        f'<table class="{sinif}"><thead><tr>{bas}</tr></thead>'
        f'<tbody>{govde}</tbody></table>'
    )


def css():

    def blok(p):
        return f"""  --surface-1: {p['surface']};
  --plane: {p['plane']};
  --text-primary: {p['ink']};
  --text-secondary: {p['ink2']};
  --muted: {p['muted']};
  --grid: {p['grid']};
  --axis: {p['axis']};
  --border: {p['border']};
  --series-1: {p['series1']};
  --good: {p['good']};
  --warning: {p['warning']};
  --critical: {p['critical']};"""

    return f""":root {{
  color-scheme: light;
{blok(LIGHT)}
}}
@media (prefers-color-scheme: dark) {{
  :root:where(:not([data-theme="light"])) {{
    color-scheme: dark;
{blok(DARK)}
  }}
}}
:root[data-theme="dark"] {{
  color-scheme: dark;
{blok(DARK)}
}}

* {{ box-sizing: border-box; }}

body {{
  margin: 0;
  padding: 32px 24px 64px;
  background: var(--plane);
  color: var(--text-primary);
  font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
  font-size: 14px;
  line-height: 1.6;
}}

.sayfa {{ max-width: 1120px; margin: 0 auto; }}

h1 {{ font-size: 25px; margin: 0 0 4px; }}
h2 {{ font-size: 17px; margin: 40px 0 14px; }}
h3 {{ font-size: 14px; margin: 0 0 12px; font-weight: 600; }}

.altbaslik {{ color: var(--text-secondary); margin: 0 0 8px; }}

.tema {{
  position: fixed; top: 16px; right: 16px;
  background: var(--surface-1); color: var(--text-secondary);
  border: 1px solid var(--border); border-radius: 8px;
  padding: 6px 12px; cursor: pointer; font: inherit; font-size: 13px;
}}

.kart {{
  background: var(--surface-1);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 18px 20px;
}}

.izgara {{ display: grid; gap: 16px; }}
.izgara-2 {{ grid-template-columns: repeat(auto-fit, minmax(400px, 1fr)); }}
.izgara-4 {{ grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); }}

.stat {{
  background: var(--surface-1);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 16px 18px;
}}
.stat-deger {{ font-size: 30px; font-weight: 600; line-height: 1.15; }}
.stat-etiket {{ color: var(--text-secondary); font-size: 13px; margin-top: 2px; }}
.stat-alt {{ color: var(--muted); font-size: 12px; margin-top: 4px; }}

.chart {{ width: 100%; height: auto; display: block; overflow: visible; }}
.tick, .etiket {{ fill: var(--muted); font-size: 11px; }}
.deger {{ fill: var(--text-secondary); font-size: 11px; font-weight: 600; }}
.yigin-deger {{ fill: #ffffff; font-size: 12px; font-weight: 600; }}
.bar {{ transition: opacity .12s; }}
.bar:hover {{ opacity: .78; cursor: default; }}
.bos {{ color: var(--muted); font-style: italic; }}

.efsane {{ display: flex; flex-wrap: wrap; gap: 14px; margin-top: 12px; }}
.efsane span {{ display: inline-flex; align-items: center; gap: 6px;
  color: var(--text-secondary); font-size: 12.5px; }}
.nokta {{ width: 10px; height: 10px; border-radius: 3px; display: inline-block; }}

table {{ width: 100%; border-collapse: collapse; font-size: 12.5px;
  font-variant-numeric: tabular-nums; }}
th, td {{ text-align: left; padding: 6px 10px;
  border-bottom: 1px solid var(--grid); }}
th {{ color: var(--muted); font-weight: 600; white-space: nowrap; }}
td {{ color: var(--text-secondary); }}

details {{ margin-top: 14px; }}
summary {{ cursor: pointer; color: var(--muted); font-size: 12.5px;
  user-select: none; }}
.kaydir {{ max-height: 460px; overflow: auto; margin-top: 10px; }}

#ipucu {{
  position: fixed; pointer-events: none; opacity: 0;
  background: var(--text-primary); color: var(--surface-1);
  padding: 5px 9px; border-radius: 6px; font-size: 12px;
  transition: opacity .1s; z-index: 10; white-space: nowrap;
}}

.not {{ color: var(--muted); font-size: 12.5px; margin-top: 10px; }}

.saglik {{
  margin-top: 18px; padding: 12px 16px; border-radius: 8px;
  font-size: 13.5px; line-height: 1.55; border-left: 3px solid;
}}
.saglik ul {{ margin: 6px 0 0; padding-left: 18px; }}
.saglik-ok {{
  border-left-color: var(--good);
  background: color-mix(in srgb, var(--good) 9%, transparent);
}}
.saglik-uyari {{
  border-left-color: var(--critical);
  background: color-mix(in srgb, var(--critical) 10%, transparent);
}}
"""


def rapor_olustur(ozet, satirlar):

    # ---------- kapsam ----------
    if ozet.get("belge_filtresi"):
        kapsam_metni = esc(ozet["belge_filtresi"])
    else:
        belgeler = ozet.get("sonuclardaki_belgeler") or []
        kapsam_metni = (
            f"{len(belgeler)} belge — " + esc(", ".join(belgeler[:4]))
            if belgeler else "tum index"
        )

    # ---------- saglik seridi (C1) ----------
    saglik_html = saglik_seridi(ozet)

    # ---------- stat tile'lar ----------
    statlar = "".join([
        stat(f"%{ozet.get('recall@5', 0)}", "Recall@5",
             f"dogru chunk ilk {ozet.get('top_k', 5)} icinde"),
        stat(ozet.get("mrr", 0), "MRR",
             "ortalama karsilikli sira"),
        stat(
            f"%{ozet.get('grounded')}" if ozet.get("judge_calisti")
            else "-",
            "Grounded",
            "GLM: kaynaklarla destekli",
        ),
        stat(
            f"{ozet.get('uctan_uca', {}).get('p50', 0)} sn"
            if ozet.get("uctan_uca") else "-",
            "Uctan uca p50",
            "retrieval + T1 + GLM",
        ),
    ])

    # ---------- recall ----------
    recall_veri = [
        (f"@{k}", ozet.get(f"recall@{k}", 0)) for k in (1, 3, 5, 10)
    ]

    recall_tablo = tablo(
        ["k", "Recall", "NDCG"],
        [(f"@{k}", f"%{ozet.get(f'recall@{k}', 0)}",
          ozet.get(f"ndcg@{k}", 0)) for k in (1, 3, 5, 10)],
    )

    # ---------- rank dagilimi ----------
    kovalar = [("1", 0), ("2", 0), ("3", 0), ("4-5", 0),
               ("6-10", 0), ("bulunamadi", 0)]
    kova = dict(kovalar)

    for s in satirlar:
        r = s.get("rank")
        if not r:
            kova["bulunamadi"] += 1
        elif r == 1:
            kova["1"] += 1
        elif r == 2:
            kova["2"] += 1
        elif r == 3:
            kova["3"] += 1
        elif r <= 5:
            kova["4-5"] += 1
        elif r <= 10:
            kova["6-10"] += 1
        else:
            kova["bulunamadi"] += 1

    rank_veri = [
        (ad, kova[ad], "--muted" if ad == "bulunamadi" else None)
        for ad, _ in kovalar
    ]

    # ---------- verdict ----------
    verdict_bolum = ""

    if ozet.get("judge_calisti"):

        vd = [
            ("PASS", ozet.get("verdict_PASS", 0), "--good", "✓"),
            ("NEED_REVISION", ozet.get("verdict_NEED_REVISION", 0),
             "--warning", "!"),
            ("FAIL", ozet.get("verdict_FAIL", 0), "--critical", "✕"),
        ]

        efsane = "".join(
            f'<span><i class="nokta" style="background:var({renk})"></i>'
            f'{ikon} {esc(ad)} — %{deger}</span>'
            for ad, deger, renk, ikon in vd
        )

        kalite_tablo = tablo(
            ["olcut", "oran"],
            [
                ("Grounded", f"%{ozet.get('grounded')}"),
                ("Hallucination", f"%{ozet.get('hallucination')}"),
                ("Contradiction", f"%{ozet.get('contradiction')}"),
                ("Ortalama confidence",
                 ozet.get("ortalama_confidence", "-")),
            ],
        )

        verdict_bolum = f"""
    <h2>Cevap kalitesi</h2>
    <div class="izgara izgara-2">
      <div class="kart">
        <h3>GLM verdict dagilimi</h3>
        {yigin_bar(vd)}
        <div class="efsane">{efsane}</div>
        <p class="not">{ozet['judge_calisti']} cevap yargilandi.
        Renkler ikon ve etiketle birlikte veriliyor.</p>
      </div>
      <div class="kart">
        <h3>Groundedness</h3>
        {kalite_tablo}
      </div>
    </div>"""

    # ---------- gecikme ----------
    gecikme_bolum = ""

    if ozet.get("gecikme"):

        g = ozet["gecikme"]

        # ONEMLI: T1 ~35 sn, embedding ~0.04 sn. Ayni eksende
        # cizilirse hizli asamalar sifir genislikte gorunuyor.
        # Cift eksen YASAK; cozum iki ayri grafik.

        yerel_ad = [
            "embedding", "vector_search", "bm25_search",
            "fusion", "parent_fetch",
        ]

        uzak_ad = ["rerank", "t1", "glm"]

        yerel = [
            (ad, g[ad]["p50"] * 1000, g[ad]["p95"] * 1000)
            for ad in yerel_ad if ad in g
        ]

        uzak = [
            (ad, g[ad]["p50"], g[ad]["p95"])
            for ad in uzak_ad if ad in g
        ]

        gecikme_tablo = tablo(
            ["asama", "ort", "p50", "p95", "max", "n"],
            [(ad, d["ortalama"], d["p50"], d["p95"], d["max"], d["n"])
             for ad, d in g.items()],
        )

        yerel_toplam = sum(p50 for _, p50, _ in yerel)
        uzak_toplam = sum(p50 for _, p50, _ in uzak)

        efsane = """<div class="efsane">
        <span><i class="nokta" style="background:var(--series-1)"></i>p50 (dolgu)</span>
        <span><i class="nokta" style="background:var(--text-secondary);
          width:3px;height:12px;border-radius:1px"></i>p95 (cizgi)</span>
      </div>"""

        gecikme_bolum = f"""
    <h2>Gecikme</h2>
    <p class="altbaslik">Yerel asamalar milisaniye, uzak model
    cagrilari saniye olceginde — ayni eksende cizilmiyorlar.</p>
    <div class="izgara izgara-2">
      <div class="kart">
        <h3>Yerel asamalar (milisaniye)</h3>
        {yatay_bar_p50_p95(yerel, birim="ms", ondalik=1)}
        {efsane}
        <p class="not">Toplam p50: {yerel_toplam:.0f} ms —
        uctan uca surenin ihmal edilebilir kismi.</p>
      </div>
      <div class="kart">
        <h3>Uzak model cagrilari (saniye)</h3>
        {yatay_bar_p50_p95(uzak, birim="s", ondalik=2)}
        {efsane}
        <p class="not">Toplam p50: {uzak_toplam:.1f} sn —
        darbogaz burada.</p>
      </div>
    </div>
    <div class="kart" style="margin-top:16px">
      <h3>Tum asamalar</h3>
      <div class="kaydir">{gecikme_tablo}</div>
    </div>"""

    # ---------- soru tablosu ----------
    soru_satirlari = []

    for s in sorted(satirlar, key=lambda x: (x.get("rank") or 999)):
        soru_satirlari.append((
            s.get("id"),
            (s.get("soru") or "")[:90],
            s.get("rank") or "-",
            "evet" if s.get("parent_hit") else "hayir",
            s.get("verdict") or s.get("verifier_status") or "-",
            s.get("confidence") if s.get("confidence") is not None else "-",
            f"{s.get('t_t1'):.1f}" if isinstance(s.get("t_t1"), float) else "-",
        ))

    # ---------- konfig ----------
    konfig = tablo(
        ["ayar", "deger"],
        [
            ("Belge kapsami",
             ozet.get("belge_filtresi") or "tum index"),
            ("Soru sayisi", ozet.get("gecerli")),
            ("Elenen (elle)", ozet.get("elenen_soru")),
            ("Hatali", ozet.get("hatali")),
            ("top_k", ozet.get("top_k")),
            ("Parent hit", f"%{ozet.get('parent_hit')}"),
            ("Hic bulunamayan", f"%{ozet.get('hic_bulunamayan')}"),
            ("Ortalama rank", ozet.get("ortalama_rank")),
            ("Madde iceren soru", f"%{ozet.get('madde_iceren_soru', 0)}"),
            ("Ortalama ortak aday",
             ozet.get("ortalama_ortak_aday", "-")),
        ],
    )

    return f"""<!DOCTYPE html>
<html lang="tr"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RAG Benchmark Raporu</title>
<style>{css()}</style>
</head><body>
<button class="tema" onclick="temaDegistir()">Tema</button>
<div id="ipucu"></div>

<div class="sayfa">

  <h1>RAG Benchmark Raporu</h1>
  <p class="altbaslik">
    Mursit-Large → OpenSearch (hibrit) → BGE Reranker → T1 → GLM Verifier
  </p>
  <p class="altbaslik"><strong>Kapsam:</strong> {kapsam_metni}</p>

  {saglik_html}

  <div class="izgara izgara-4" style="margin-top:20px">{statlar}</div>

  <h2>Retrieval</h2>
  <div class="izgara izgara-2">
    <div class="kart">
      <h3>Recall@k — dogru chunk ilk k icinde mi</h3>
      {dikey_bar(recall_veri, tavan=100)}
      <details><summary>Tablo gorunumu</summary>{recall_tablo}</details>
    </div>
    <div class="kart">
      <h3>Dogru chunk hangi sirada bulundu</h3>
      {dikey_bar(rank_veri, birim="")}
      <p class="not">Gri sutun: dogru chunk dondurulen sonuclarda hic yok.</p>
    </div>
  </div>
{verdict_bolum}
{gecikme_bolum}

  <h2>Konfigurasyon</h2>
  <div class="kart">{konfig}</div>

  <h2>Soru bazinda sonuclar</h2>
  <div class="kart">
    <div class="kaydir">
      {tablo(["id", "soru", "rank", "parent", "verdict", "conf", "T1 sn"],
             soru_satirlari)}
    </div>
    <p class="not">Sira: dogru chunk'in bulundugu sira (once en iyiler).</p>
  </div>

</div>

<script>
function temaDegistir() {{
  const k = document.documentElement;
  const su = k.getAttribute('data-theme');
  const koyu = su ? su === 'dark'
    : matchMedia('(prefers-color-scheme: dark)').matches;
  k.setAttribute('data-theme', koyu ? 'light' : 'dark');
}}

const ipucu = document.getElementById('ipucu');

document.addEventListener('mouseover', e => {{
  const t = e.target.closest('[data-tip]');
  if (!t) return;
  ipucu.textContent = t.getAttribute('data-tip');
  ipucu.style.opacity = '1';
}});

document.addEventListener('mousemove', e => {{
  if (ipucu.style.opacity !== '1') return;
  ipucu.style.left = (e.clientX + 14) + 'px';
  ipucu.style.top = (e.clientY - 30) + 'px';
}});

document.addEventListener('mouseout', e => {{
  if (e.target.closest('[data-tip]')) ipucu.style.opacity = '0';
}});
</script>
</body></html>"""


def main():

    ozet_yol = os.path.join(OUT_DIR, "summary.json")
    sonuc_yol = os.path.join(OUT_DIR, "results.jsonl")

    if not os.path.exists(ozet_yol):
        raise SystemExit(
            f"{ozet_yol} yok.\nOnce calistir: python tools/bench_run.py"
        )

    with open(ozet_yol, encoding="utf-8") as f:
        ozet = json.load(f)

    # summary.json ile ayni satirlar: guncel veri setine ait, ayni id
    # icin son satir (bench_run.ozetle ile tutarli)
    satirlar = bench_data.sonuclari_oku(sonuc_yol)

    if os.path.exists(os.path.join(OUT_DIR, bench_data.JSONL_ADI)):
        kayitlar, _ = bench_data.veri_seti_oku(OUT_DIR)
        satirlar, _ = bench_data.guncel_satirlar(satirlar, kayitlar)
    else:
        satirlar = bench_data.son_satirlar(satirlar)

    cikti = os.path.join(OUT_DIR, "report.html")

    with open(cikti, "w", encoding="utf-8") as f:
        f.write(rapor_olustur(ozet, satirlar))

    print(f"Rapor yazildi: {cikti}")
    print(f"  {len(satirlar)} soru, {ozet.get('gecerli')} gecerli")
    print()
    print("Tarayicida ac:")
    print(f"  xdg-open {cikti}")


if __name__ == "__main__":
    main()
