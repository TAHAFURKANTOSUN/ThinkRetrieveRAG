"""
DEPRECATED - eski, streaming'siz T1 client.

Bu modul artik sadece geriye donuk uyumluluk icin duruyor ve
app.t1_client_streaming'e yonlendiriyor.

Neden emekliye ayrildi:

- Istege `stream` alanini hic eklemiyordu -> Kaggle tarafi
  non-stream dala dusuyordu. Cloudflare'de 100 sn origin
  timeout'una takilip 524 donuyordu.
- `thinking` alanini gondermiyordu.
- `max_tokens=1024` sabitti, .env icindeki T1_MAX_TOKENS'i eziyordu.
- Tek `timeout=180` degeri vardi (connect ve read ayni), retry yoktu.
- T1_API_URL tanimsizsa `AttributeError: 'NoneType'` veriyordu.

Yeni kod dogrudan sunu kullansin:

    from app.t1_client_streaming import chat_with_t1, T1Error
"""

import warnings

from app.t1_client_streaming import (  # noqa: F401
    T1Error,
    T1StreamInterrupted,
    chat_with_t1,
    clean_response,
)


warnings.warn(
    "app.t1_client emekliye ayrildi. "
    "app.t1_client_streaming kullan.",
    DeprecationWarning,
    stacklevel=2,
)


__all__ = [
    "chat_with_t1",
    "clean_response",
    "T1Error",
    "T1StreamInterrupted",
]
