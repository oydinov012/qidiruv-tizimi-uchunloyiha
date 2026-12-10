"""
Qidiruv indeksi: vektorlar (.npy fayllarda) + BM25 (xotirada).

Saqlash sxemasi:
  * har bir hujjat uchun data/vectors/doc_<id>.npy — (bo'laklar_soni x 1024) matritsa;
    i-qator = position == i bo'lgan bo'lakning vektori;
  * bo'laklar matni SQLite'dagi Chunk jadvalida.
Qidiruvda barcha "tayyor" hujjatlarning matritsalari bitta katta matritsaga
yig'iladi va so'rov vektoriga bir marta ko'paytiriladi (brute-force).
~3000 bo'lak x 1024 o'lcham ≈ 12 MB — bu millisekundlarda hisoblanadi,
shuning uchun FAISS kabi maxsus vektor bazasi shart emas.

Indeks xotirada saqlanadi va faqat hujjatlar to'plami o'zgarganda
(yangi hujjat tayyor bo'lganda yoki o'chirilganda) qayta quriladi.
"""
import logging
import threading
from dataclasses import dataclass

import numpy as np
from django.conf import settings

from documents.models import Chunk, Document

from .bm25 import BM25Index
from .text_utils import search_terms

logger = logging.getLogger(__name__)


# --- Vektorlarni diskka yozish / o'chirish ---------------------------------

def save_vectors(document: Document, vectors: np.ndarray) -> None:
    settings.VECTORS_DIR.mkdir(parents=True, exist_ok=True)
    np.save(document.vectors_path, vectors.astype(np.float32))


def delete_vectors(document: Document) -> None:
    document.vectors_path.unlink(missing_ok=True)


# --- Xotiradagi indeks -------------------------------------------------------

@dataclass
class SearchIndex:
    signature: tuple          # qaysi hujjatlar holatidan qurilgani
    chunk_ids: np.ndarray     # i-qator qaysi Chunk'ga tegishli
    doc_ids: np.ndarray       # i-qator qaysi Document'ga tegishli (filtr uchun)
    vectors: np.ndarray       # (n, dim) normallashtirilgan vektorlar
    bm25: BM25Index

    @property
    def size(self) -> int:
        return len(self.chunk_ids)


_cache: SearchIndex | None = None
_lock = threading.Lock()


def _current_signature() -> tuple:
    """Tayyor hujjatlar ro'yxatining "barmoq izi". O'zgarsa — indeks eskirgan."""
    return tuple(
        Document.objects.filter(status=Document.Status.READY)
        .order_by("id")
        .values_list("id", "chunk_count", "updated_at")
    )


def _build(signature: tuple) -> SearchIndex:
    chunk_ids, doc_ids, matrices, terms = [], [], [], []
    for doc_id, chunk_count, _ in signature:
        doc = Document(pk=doc_id)
        try:
            vectors = np.load(doc.vectors_path)
        except FileNotFoundError:
            logger.warning("Hujjat %s uchun vektor fayli topilmadi, o'tkazib yuborildi.", doc_id)
            continue
        rows = list(
            Chunk.objects.filter(document_id=doc_id).order_by("position").values_list("id", "text_norm")
        )
        if len(rows) != len(vectors):
            logger.warning("Hujjat %s: bo'laklar (%s) va vektorlar (%s) soni mos emas.",
                           doc_id, len(rows), len(vectors))
            continue
        matrices.append(vectors)
        for chunk_id, text_norm in rows:
            chunk_ids.append(chunk_id)
            doc_ids.append(doc_id)
            terms.append(search_terms(text_norm, settings.BM25_PREFIX_LEN))

    vectors = np.vstack(matrices) if matrices else np.zeros((0, 1), dtype=np.float32)
    logger.info("Qidiruv indeksi qurildi: %s ta bo'lak.", len(chunk_ids))
    return SearchIndex(
        signature=signature,
        chunk_ids=np.array(chunk_ids, dtype=np.int64),
        doc_ids=np.array(doc_ids, dtype=np.int64),
        vectors=vectors,
        bm25=BM25Index(terms),
    )


def get_index() -> SearchIndex:
    """Joriy indeksni qaytaradi; hujjatlar o'zgargan bo'lsa, avval qayta quradi."""
    global _cache
    signature = _current_signature()
    with _lock:
        if _cache is None or _cache.signature != signature:
            _cache = _build(signature)
        return _cache
