"""
Matnni vektorga aylantirish (embedding) — ma'no bo'yicha qidiruvning asosi.

Model (standart: BAAI/bge-m3) har bir matnni 1024 o'lchamli vektorga
aylantiradi. Ma'nosi yaqin matnlarning vektorlari ham yaqin bo'ladi, hatto
so'zlar boshqacha bo'lsa ham ("ish haqi" ~ "maosh").
Vektorlar uzunligi 1 ga keltiriladi (normalize), shunda ikki vektorning
skalyar ko'paytmasi to'g'ridan-to'g'ri kosinus o'xshashlikka teng bo'ladi.
"""
import logging
import threading

import numpy as np
from django.conf import settings

from . import models_state

logger = logging.getLogger(__name__)

_model = None
_lock = threading.Lock()


def _prefixes(model_name: str) -> tuple[str, str]:
    """E5 oilasidagi modellar so'rov va matn oldiga maxsus prefiks talab qiladi.

    bge-m3 uchun prefiks kerak emas.
    """
    if "e5" in model_name.lower():
        return "query: ", "passage: "
    return "", ""


def get_model():
    """Modelni bir marta yuklaydi va keyin qayta ishlatadi (lazy singleton).

    Lock ikki oqim (fon ishchisi va veb-so'rov) bir vaqtda ikki marta
    yuklab qo'ymasligi uchun kerak.
    """
    global _model
    if _model is not None:
        return _model
    with _lock:
        if _model is None:
            from sentence_transformers import SentenceTransformer

            name = settings.EMBEDDING_MODEL
            device = models_state.get_device()
            models_state.set_state("embedding", "loading", name)
            logger.info("Embedding modeli yuklanmoqda: %s (%s)", name, device)
            try:
                model = SentenceTransformer(name, device=device)
                model.max_seq_length = settings.MAX_SEQ_LENGTH
            except Exception as exc:
                models_state.set_state("embedding", "error", str(exc))
                raise
            _model = model
            models_state.set_state("embedding", "ready", name)
            logger.info("Embedding modeli tayyor.")
    return _model


def embed_passages(texts: list[str]) -> np.ndarray:
    """Hujjat bo'laklarini vektorga aylantiradi. Natija: (len(texts), dim) float32 matritsa."""
    _, passage_prefix = _prefixes(settings.EMBEDDING_MODEL)
    vectors = get_model().encode(
        [passage_prefix + t for t in texts],
        batch_size=settings.EMBED_BATCH_SIZE,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )
    return vectors.astype(np.float32)


def embed_query(text: str) -> np.ndarray:
    """Qidiruv so'rovini vektorga aylantiradi. Natija: (dim,) float32 vektor."""
    query_prefix, _ = _prefixes(settings.EMBEDDING_MODEL)
    vector = get_model().encode(
        [query_prefix + text],
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False,
    )[0]
    return vector.astype(np.float32)
