"""
Natija parchasini tayyorlash: so'rovdagi so'zlarni bo'yash va qisqa "oyna" kesib olish.

So'zlar normallashtirilgan o'zak bo'yicha solishtiriladi, shuning uchun:
  * "maosh" so'rovi matndagi "Маошни" (kirill, qo'shimcha bilan) so'zini ham bo'yaydi;
  * apostrof turlari farq qilmaydi.
"""
from django.conf import settings
from django.utils.html import escape
from django.utils.safestring import mark_safe

from .text_utils import STOPWORDS, normalize_text, stem, tokenize


def query_stems(query: str) -> set[str]:
    n = settings.BM25_PREFIX_LEN
    return {stem(t, n) for t in tokenize(normalize_text(query)) if t not in STOPWORDS and len(t) > 2}


def _matches(word: str, stems: set[str]) -> bool:
    n = settings.BM25_PREFIX_LEN
    return any(stem(t, n) in stems for t in tokenize(normalize_text(word)))


def _render(words: list[str], flags: list[bool]) -> str:
    """So'zlarni HTML'ga aylantiradi. Har bir so'z avval escape qilinadi (XSS himoyasi)."""
    return " ".join(f"<mark>{escape(w)}</mark>" if f else escape(w) for w, f in zip(words, flags))


def build_snippet(text: str, query: str, window: int = 60) -> dict:
    """Qaytaradi: {"short": qisqa parcha, "full": to'liq matn, "truncated": qisqartirildimi}.

    Qisqa parcha — `window` so'zlik shunday oynaki, unda so'rov so'zlari eng ko'p uchraydi.
    """
    stems = query_stems(query)
    words = text.split()
    flags = [_matches(w, stems) for w in words] if stems else [False] * len(words)
    full = _render(words, flags)

    if len(words) <= window:
        return {"short": mark_safe(full), "full": mark_safe(full), "truncated": False}

    # Sirpanuvchi oyna: har bir boshlanish nuqtasi uchun ichidagi mos so'zlar soni.
    best_start, best_count = 0, sum(flags[:window])
    count = best_count
    for start in range(1, len(words) - window + 1):
        count += flags[start + window - 1] - flags[start - 1]
        if count > best_count:
            best_start, best_count = start, count
    # Mos so'z oynaning eng chetida qolmasin: biroz oldinroqdan boshlaymiz.
    best_start = max(0, best_start - 5) if best_count else 0
    end = min(len(words), best_start + window)

    short = _render(words[best_start:end], flags[best_start:end])
    if best_start > 0:
        short = "… " + short
    if end < len(words):
        short += " …"
    return {"short": mark_safe(short), "full": mark_safe(full), "truncated": True}
