"""Ortak metin yardimcilari."""


def clip_at_word(text, limit, marker=" [...]"):
    """Metni `limit` karaktere kirpar, sonuna `marker` ekler.

    Kelime sinirindan keser. AMA: kesme noktasi yakininda bosluk
    yoksa rsplit metni neredeyse sifira indirir (uzun tablo/numara
    dizileri, bosluksuz OCR ciktilari). Bu durumda sert kesme daha
    az bilgi kaybettirir.

    main.py (context butcesi), verifier.py (GLM istemi) ve
    qa_memory.py (ornek/istem butcesi) ayni kurali kullanir.
    """

    text = text or ""

    if len(text) <= limit:
        return text

    kirpik = text[:limit]

    sinirdan = kirpik.rsplit(" ", 1)[0]

    if len(sinirdan) >= 0.8 * len(kirpik):
        kirpik = sinirdan

    return kirpik + marker
