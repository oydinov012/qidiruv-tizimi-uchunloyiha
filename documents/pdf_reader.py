"""
PDF'dan sahifama-sahifa matn olish (PyMuPDF yordamida).

Natija: har bir sahifa uchun tozalangan matn. Tozalash:
  * qator oxiridagi tire bilan bo'lingan so'zlar tiklanadi ("hisob-\\nlash" -> "hisoblash");
  * bitta xatboshi ichidagi qator uzilishlari bo'shliqqa almashtiriladi;
  * deyarli har sahifada takrorlanadigan sarlavha/pastki yozuvlar va sahifa raqamlari olib tashlanadi.
OCR qilinmaydi: matn qatlami yo'q (skaner qilingan) sahifalar bo'sh qoladi.
"""
import re
from collections import Counter
from dataclasses import dataclass

import pymupdf


@dataclass
class PageText:
    number: int  # 1 dan boshlanadigan sahifa raqami
    text: str    # tozalangan matn; xatboshilar "\n\n" bilan ajratilgan


# Faqat raqamdan iborat blok: "12", "- 12 -", "12 / 80", "12-bet" kabi sahifa raqamlari.
PAGE_NUMBER_RE = re.compile(r"^[\s\-–—]*\d{1,4}(\s*/\s*\d{1,4})?[\s\-–—]*(bet|sahifa|b\.)?\s*$", re.I)
# Bundan uzun blok sarlavha/pastki yozuv (kolontitul) deb hisoblanmaydi.
MAX_HEADER_WORDS = 15
# Qator oxirida tire + keyingi qator kichik harf bilan boshlansa — so'z bo'lingan.
HYPHEN_BREAK_RE = re.compile(r"(\w)[-‐­]\n(?=[a-zа-яёўқғҳ])")


def join_lines(block_text: str) -> str:
    """Bitta blok (xatboshi) ichidagi qatorlarni birlashtiradi."""
    text = HYPHEN_BREAK_RE.sub(r"\1", block_text)
    text = text.replace("\n", " ")
    return re.sub(r"\s+", " ", text).strip()


def _block_signature(text: str) -> str:
    """Takrorlanuvchi sarlavhalarni solishtirish uchun: raqamlar '#' ga almashtiriladi.

    Masalan, "Mehnat kodeksi — 12" va "Mehnat kodeksi — 13" bir xil imzo beradi.
    """
    return re.sub(r"\d+", "#", text.lower()).strip()


def remove_headers_and_footers(pages_blocks: list[list[str]]) -> list[list[str]]:
    """Sahifa raqamlari va ko'p sahifalarda takrorlanadigan sarlavhalarni olib tashlaydi.

    Har sahifaning faqat birinchi 2 va oxirgi 2 blokiga qaraymiz (sarlavha va
    pastki yozuv odatda shu yerda bo'ladi). Agar biror blok sahifalarning
    kamida yarmida (va kamida 3 ta sahifada) uchrasa, u kolontitul deb hisoblanadi.
    Faqat qisqa bloklar (<= 15 so'z) hisobga olinadi: uzun matn kolontitul bo'lmaydi.
    """
    n_pages = len(pages_blocks)
    counts = Counter()
    for blocks in pages_blocks:
        edge_blocks = set(blocks[:2] + blocks[-2:])
        counts.update(_block_signature(b) for b in edge_blocks if len(b.split()) <= MAX_HEADER_WORDS)

    threshold = max(3, n_pages // 2)
    repeated = {sig for sig, c in counts.items() if c >= threshold}

    cleaned = []
    for blocks in pages_blocks:
        keep = []
        last = len(blocks) - 1
        for i, b in enumerate(blocks):
            is_edge = i < 2 or i > last - 2
            if PAGE_NUMBER_RE.match(b):
                continue
            if is_edge and len(b.split()) <= MAX_HEADER_WORDS and _block_signature(b) in repeated:
                continue
            keep.append(b)
        cleaned.append(keep)
    return cleaned


def extract_pages(path) -> list[PageText]:
    """PDF faylning barcha sahifalaridan tozalangan matnni qaytaradi.

    Matni bo'lmagan sahifalar ham ro'yxatda bo'ladi (text=""), shunda sahifa
    raqamlari to'g'ri qoladi. Ularni chaqiruvchi tomon o'tkazib yuboradi.
    """
    pages_blocks: list[list[str]] = []
    with pymupdf.open(path) as pdf:
        for page in pdf:
            # "blocks" rejimi matnni xatboshi bloklariga ajratib beradi;
            # sort=True bloklarni yuqoridan pastga, chapdan o'ngga tartiblaydi.
            blocks = page.get_text("blocks", sort=True)
            texts = []
            for b in blocks:
                # b = (x0, y0, x1, y1, matn, blok_raqami, blok_turi); tur 0 = matn, 1 = rasm
                if b[6] != 0:
                    continue
                t = join_lines(b[4])
                if t:
                    texts.append(t)
            pages_blocks.append(texts)

    pages_blocks = remove_headers_and_footers(pages_blocks)
    return [
        PageText(number=i + 1, text="\n\n".join(blocks))
        for i, blocks in enumerate(pages_blocks)
    ]


def count_pages(path) -> int:
    with pymupdf.open(path) as pdf:
        return pdf.page_count
