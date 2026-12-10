"""
Sahifa matnini qidiruv uchun bo'laklarga (chunk) ajratish.

Qoidalar:
  * bo'lak hech qachon ikki sahifaga o'tmaydi — shunda sahifa raqami doim aniq;
  * hajmi ~150–250 so'z: katta bo'lak ma'noni "suyultiradi", kichigi kontekstni yo'qotadi;
  * qo'shni bo'laklar ~40 so'z ustma-ust tushadi — chegarada qolgan fikr yo'qolmasin;
  * kesish gap yoki xatboshi chegarasida bo'ladi, gap o'rtasida emas.
"""
import re
from dataclasses import dataclass

# Gap oxiri: . ! ? … dan keyin bo'shliq va katta harf/raqam/qo'shtirnoq.
SENTENCE_END_RE = re.compile(r"(?<=[.!?…])\s+(?=[\"«(\[]?[A-ZА-ЯЁЎҚҒҲ0-9])")


@dataclass
class ChunkData:
    page: int
    text: str


def split_sentences(page_text: str) -> list[str]:
    """Sahifa matnini gaplarga bo'ladi. Xatboshi chegarasi ham gap chegarasi hisoblanadi."""
    sentences = []
    for paragraph in page_text.split("\n\n"):
        paragraph = paragraph.strip()
        if paragraph:
            sentences.extend(s.strip() for s in SENTENCE_END_RE.split(paragraph) if s.strip())
    return sentences


def _split_long(sentence: str, max_words: int) -> list[str]:
    """Juda uzun "gap"ni (masalan, nuqtasiz jadval matnini) max_words bo'yicha bo'ladi."""
    words = sentence.split()
    return [" ".join(words[i : i + max_words]) for i in range(0, len(words), max_words)]


def _word_count(sentences: list[str]) -> int:
    return sum(len(s.split()) for s in sentences)


def chunk_page(
    page_number: int,
    page_text: str,
    target_words: int = 200,
    max_words: int = 250,
    overlap_words: int = 40,
    min_words: int = 60,
) -> list[ChunkData]:
    """Bitta sahifani bo'laklarga ajratadi.

    Algoritm: gaplarni ketma-ket yig'amiz. Bo'lak target_words ga yetganda yoki
    keyingi gap max_words dan oshirib yuborsa, bo'lakni yopamiz. Yangi bo'lak
    oldingisining oxirgi gaplaridan (jami <= overlap_words so'z) boshlanadi.
    Sahifa oxirida juda kichik bo'lak qolsa (< min_words), u oldingisiga qo'shiladi.
    """
    sentences = []
    for s in split_sentences(page_text):
        sentences.extend(_split_long(s, max_words) if len(s.split()) > max_words else [s])
    if not sentences:
        return []

    chunks: list[list[str]] = []
    current: list[str] = []      # joriy bo'lakdagi barcha gaplar
    new_in_current: list[str] = []  # ulardan faqat yangilari (ustma-ust qismisiz)

    for sentence in sentences:
        n = len(sentence.split())
        cur_words = _word_count(current)
        if new_in_current and (cur_words >= target_words or cur_words + n > max_words):
            chunks.append(current)
            # Ustma-ust qism: oxirgi gaplardan overlap_words ga sig'adiganlari.
            overlap: list[str] = []
            for prev in reversed(current):
                if _word_count(overlap) + len(prev.split()) > overlap_words:
                    break
                overlap.insert(0, prev)
            # Ustma-ust qism + yangi gap max_words dan oshsa, ustma-ustni qisqartiramiz.
            while overlap and _word_count(overlap) + n > max_words:
                overlap.pop(0)
            current = overlap
            new_in_current = []
        current.append(sentence)
        new_in_current.append(sentence)

    if new_in_current:
        if chunks and _word_count(new_in_current) < min_words:
            # Kichik "dum"ni oldingi bo'lakka qo'shamiz (ustma-ust qism takrorlanmaydi).
            chunks[-1] = chunks[-1] + new_in_current
        else:
            chunks.append(current)

    return [ChunkData(page=page_number, text=" ".join(c)) for c in chunks]


def chunk_pages(pages, **params) -> list[ChunkData]:
    """Barcha sahifalarni bo'laklaydi. `pages` — pdf_reader.PageText ro'yxati."""
    result = []
    for page in pages:
        if page.text.strip():
            result.extend(chunk_page(page.number, page.text, **params))
    return result
