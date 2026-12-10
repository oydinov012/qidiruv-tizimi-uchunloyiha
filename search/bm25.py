"""
BM25 — klassik kalit so'z qidiruvi (Okapi BM25 formulasi).

Nega kerak: embedding ma'noni yaxshi topadi, lekin aniq atama, ism, raqam yoki
qisqartmani ("QQS", "12-modda") ba'zan o'tkazib yuboradi. BM25 aynan shu
so'zlar uchraydigan bo'laklarni topadi.

Formula (har bir so'rov atamasi t va bo'lak d uchun):
    idf(t) * tf * (k1 + 1) / (tf + k1 * (1 - b + b * |d| / avgdl))
  tf     — atama bo'lakda necha marta uchragani;
  idf    — atama qanchalik kam uchrasa, shuncha muhim;
  |d|    — bo'lak uzunligi, avgdl — o'rtacha uzunlik (uzun bo'laklar jazolanadi);
  k1=1.5, b=0.75 — adabiyotdagi standart qiymatlar.
Kutubxona o'rniga o'zimiz yozdik: 50 qator, tushunarli va qo'shimcha bog'liqlik yo'q.
"""
import math
from collections import Counter, defaultdict

import numpy as np


class BM25Index:
    def __init__(self, documents_terms: list[list[str]], k1: float = 1.5, b: float = 0.75):
        """documents_terms — har bir bo'lak uchun atamalar ro'yxati."""
        self.k1 = k1
        self.b = b
        self.n_docs = len(documents_terms)
        self.doc_len = np.array([len(t) for t in documents_terms], dtype=np.float32)
        self.avgdl = float(self.doc_len.mean()) if self.n_docs else 0.0

        # Teskari indeks: atama -> [(bo'lak_raqami, tf), ...]
        # Shunda so'rovda faqat shu atamalar uchraydigan bo'laklarni ko'ramiz.
        self.postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for i, terms in enumerate(documents_terms):
            for term, tf in Counter(terms).items():
                self.postings[term].append((i, tf))

        # idf: Lucene'dagi kabi "+1" varianti — doim musbat bo'ladi.
        self.idf = {
            term: math.log(1 + (self.n_docs - len(p) + 0.5) / (len(p) + 0.5))
            for term, p in self.postings.items()
        }

    def scores(self, query_terms: list[str]) -> np.ndarray:
        """Har bir bo'lak uchun BM25 ballini qaytaradi (atama uchramasa 0)."""
        scores = np.zeros(self.n_docs, dtype=np.float32)
        if not self.n_docs:
            return scores
        for term in set(query_terms):
            postings = self.postings.get(term)
            if not postings:
                continue
            idf = self.idf[term]
            for i, tf in postings:
                norm = self.k1 * (1 - self.b + self.b * self.doc_len[i] / self.avgdl)
                scores[i] += idf * tf * (self.k1 + 1) / (tf + norm)
        return scores
