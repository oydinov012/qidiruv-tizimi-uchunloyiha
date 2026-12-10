"""
Reciprocal Rank Fusion (RRF) — bir nechta reyting ro'yxatini bittaga birlashtirish.

Muammo: dense qidiruv kosinus beradi (0..1), BM25 esa istalgan musbat son
(masalan 0..25). Bu ballarni to'g'ridan-to'g'ri qo'shib bo'lmaydi.
RRF ballarga emas, O'RINLARGA qaraydi:
    rrf(d) = sum( 1 / (k + o'rin) )   har bir ro'yxat bo'yicha
Ikkala ro'yxatda ham yuqorida turgan bo'lak eng katta ball oladi.
k=60 — RRF muallifi (Cormack va boshq., 2009) tavsiya qilgan qiymat.
"""


def reciprocal_rank_fusion(rankings: list[list[int]], k: int = 60) -> list[tuple[int, float]]:
    """rankings — har biri eng yaxshisidan boshlab tartiblangan id'lar ro'yxati.

    Qaytaradi: [(id, rrf_ball), ...] ball kamayishi tartibida.
    """
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda x: x[1], reverse=True)
