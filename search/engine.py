"""
Qidiruvning asosiy jarayoni (pipeline):

  so'rov --normallashtirish--> 
     1) dense (ma'no) qidiruv: eng yaqin 50 ta bo'lak (kosinus o'xshashlik)
     2) BM25 (kalit so'z) qidiruv: eng mos 50 ta bo'lak
     3) RRF: ikki ro'yxat bitta ro'yxatga birlashtiriladi
     4) reranker: birinchi 30 nomzod cross-encoder bilan baholanadi
     5) foiz bo'yicha saralanib, eng yaxshi 10 tasi qaytariladi

O'xshashlik foizi:
  * reranker yoqilgan:  sigmoid(reranker logiti) * 100
  * reranker o'chirilgan: kosinus o'xshashlik * 100
Natijalar aynan shu foiz bo'yicha saralanadi, shuning uchun tartib va foiz
doim bir-biriga mos keladi (yuqoridagi natijaning foizi pastdagidan kichik bo'lmaydi).
"""
import time
from dataclasses import dataclass, field

import numpy as np
from django.conf import settings

from documents.models import Chunk

from . import embeddings, reranker
from .fusion import reciprocal_rank_fusion
from .index import get_index
from .text_utils import normalize_text, search_terms

# Natija qaysi usul bilan topilgani ("nega topildi" belgisi uchun).
MATCH_BOTH = "both"          # ma'no + kalit so'z
MATCH_SEMANTIC = "semantic"  # faqat ma'no
MATCH_KEYWORD = "keyword"    # faqat kalit so'z


@dataclass
class SearchResult:
    chunk_id: int
    document_id: int
    document_title: str
    page: int
    text: str            # asl matn (ekranda ko'rsatiladi)
    percent: float       # 0..100
    match_type: str
    cosine: float        # diagnostika uchun


@dataclass
class SearchResponse:
    query: str
    results: list[SearchResult] = field(default_factory=list)
    used_reranker: bool = False
    elapsed_ms: int = 0
    indexed_chunks: int = 0


def _top_k(scores: np.ndarray, k: int, valid: np.ndarray) -> list[int]:
    """Faqat `valid` qatorlar ichidan eng katta k ta ballning indekslari (kamayish tartibida)."""
    candidates = np.flatnonzero(valid)
    if candidates.size == 0:
        return []
    k = min(k, candidates.size)
    # argpartition — to'liq saralashdan tezroq: avval k ta eng kattasini ajratamiz,
    # keyin faqat ularni saralaymiz.
    part = candidates[np.argpartition(-scores[candidates], k - 1)[:k]]
    return part[np.argsort(-scores[part])].tolist()


def search(query: str, document_ids: list[int] | None = None,
           use_reranker: bool | None = None) -> SearchResponse:
    started = time.perf_counter()
    if use_reranker is None:
        use_reranker = settings.USE_RERANKER
    response = SearchResponse(query=query, used_reranker=use_reranker)

    query_norm = normalize_text(query)
    index = get_index()
    response.indexed_chunks = index.size
    if not query_norm or index.size == 0:
        return response

    # Fayl bo'yicha filtr: qaysi qatorlar qidiruvda qatnashadi.
    if document_ids:
        allowed = np.isin(index.doc_ids, document_ids)
    else:
        allowed = np.ones(index.size, dtype=bool)

    # 1) Dense qidiruv. Vektorlar normallashtirilgan => skalyar ko'paytma = kosinus.
    query_vec = embeddings.embed_query(query_norm)
    cosine = index.vectors @ query_vec
    dense_rank = _top_k(cosine, settings.DENSE_TOP_K, allowed)

    # 2) BM25 qidiruv. Ball 0 bo'lsa (birorta so'z uchramagan) — nomzod emas.
    bm25_scores = index.bm25.scores(search_terms(query_norm, settings.BM25_PREFIX_LEN))
    bm25_rank = _top_k(bm25_scores, settings.BM25_TOP_K, allowed & (bm25_scores > 0))

    # 3) RRF bilan birlashtirish.
    fused = reciprocal_rank_fusion([dense_rank, bm25_rank], k=settings.RRF_K)
    candidates = [row for row, _ in fused[: settings.RERANK_TOP_K]]

    chunks = Chunk.objects.select_related("document").in_bulk(
        [int(index.chunk_ids[row]) for row in candidates]
    )
    # Indeks qurilgandan keyin o'chirilgan bo'laklarni tashlab ketamiz.
    candidates = [row for row in candidates if int(index.chunk_ids[row]) in chunks]

    # 4) Foizni hisoblash.
    if use_reranker and candidates:
        texts = [chunks[int(index.chunk_ids[row])].text_norm for row in candidates]
        logits = reranker.score(query_norm, texts)
        percents = reranker.sigmoid(logits) * 100
    else:
        percents = np.clip(cosine[candidates], 0, 1) * 100

    dense_set, bm25_set = set(dense_rank), set(bm25_rank)
    results = []
    for row, percent in zip(candidates, percents):
        chunk = chunks[int(index.chunk_ids[row])]
        in_dense, in_bm25 = row in dense_set, row in bm25_set
        match = MATCH_BOTH if in_dense and in_bm25 else (MATCH_KEYWORD if in_bm25 else MATCH_SEMANTIC)
        results.append(SearchResult(
            chunk_id=chunk.id,
            document_id=chunk.document_id,
            document_title=chunk.document.title,
            page=chunk.page,
            text=chunk.text,
            percent=round(float(percent), 1),
            match_type=match,
            cosine=float(cosine[row]),
        ))

    # 5) Foiz kamayishi bo'yicha saralab, eng yaxshi 10 tasini olamiz.
    results.sort(key=lambda r: r.percent, reverse=True)
    response.results = results[: settings.RESULTS_COUNT]
    response.elapsed_ms = int((time.perf_counter() - started) * 1000)
    return response
