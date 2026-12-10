"""
O'zbekcha matnni normallashtirish va so'zlarga ajratish.

Muammo: bitta so'z turlicha yozilishi mumkin:
  * apostrof turlari: o‘zbek, o'zbek, oʻzbek, o`zbek, o’zbek;
  * yozuv: "маош" (kirill) va "maosh" (lotin).
Kompyuter uchun bular turli so'zlar. Shuning uchun indekslashdan oldin ham,
qidiruv so'rovida ham matnni bitta ko'rinishga keltiramiz:
kichik harf + bitta apostrof (') + lotin yozuvi.
Ekranda esa doim asl matn ko'rsatiladi.
"""
import re
import unicodedata

# O'zbek matnlarida apostrof o'rnida uchraydigan barcha belgilar.
APOSTROPHES = "‘’ʻʼ`´′ʹʽ'"
_APOSTROPHE_TABLE = str.maketrans({ch: "'" for ch in APOSTROPHES})

VOWELS_CYR = set("аеёиоуўэюя")
VOWELS_LAT = set("aeiou")

# O'zbek kirill -> lotin (rasmiy 1995-yilgi alifbo asosida). Rus tilidagi
# harflar ham (щ, ы ...) taxminiy mos lotin harfga o'giriladi.
CYR_TO_LAT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "ғ": "g'", "д": "d", "ё": "yo",
    "ж": "j", "з": "z", "и": "i", "й": "y", "к": "k", "қ": "q", "л": "l",
    "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
    "у": "u", "ў": "o'", "ф": "f", "х": "x", "ҳ": "h", "ч": "ch", "ш": "sh",
    "щ": "sh", "ъ": "'", "ь": "", "ы": "i", "э": "e", "ю": "yu", "я": "ya",
}


def normalize_apostrophes(text: str) -> str:
    """Barcha apostrof turlarini oddiy ' belgisiga almashtiradi."""
    return text.translate(_APOSTROPHE_TABLE)


def cyrillic_to_latin(text: str) -> str:
    """Kichik harfli o'zbek kirill matnini lotin yozuviga o'giradi.

    Ikki harf joylashuvga qarab o'qiladi:
      * "е" so'z boshida yoki unli/ъ/ь dan keyin "ye", boshqa joyda "e"
        ("ер" -> "yer", "келди" -> "keldi");
      * "ц" unlidan keyin "ts", boshqa joyda "s" ("лицей" -> "litsey", "цирк" -> "sirk").
    """
    out = []
    prev = ""  # oldingi kirill (yoki boshqa) belgi
    for ch in text:
        if ch == "е":
            out.append("ye" if (not prev.isalpha() or prev in VOWELS_CYR or prev in "ъь") else "e")
        elif ch == "ц":
            out.append("ts" if prev in VOWELS_CYR else "s")
        else:
            out.append(CYR_TO_LAT.get(ch, ch))
        prev = ch
    return "".join(out)


def normalize_text(text: str) -> str:
    """Indekslash va qidiruv uchun matnni yagona ko'rinishga keltiradi."""
    text = unicodedata.normalize("NFC", text).lower()
    text = normalize_apostrophes(text)
    text = cyrillic_to_latin(text)
    # "o '" yoki "g '" kabi ajralib qolgan apostroflarni yopishtiramiz.
    text = re.sub(r"\b([og])\s+'", r"\1'", text)
    return re.sub(r"\s+", " ", text).strip()


# So'z: harf/raqamlar, ichida apostrof bo'lishi mumkin (o'zbek, tog', ma'no).
TOKEN_RE = re.compile(r"[^\W_]+(?:'[^\W_]+)*'?")

# Juda ko'p uchraydigan, ma'no bermaydigan so'zlar (BM25 uchun).
STOPWORDS = {
    "va", "bilan", "uchun", "bu", "u", "shu", "ham", "esa", "lekin", "yoki", "ammo",
    "bo'lib", "bo'lsa", "hamda", "kabi", "deb", "edi", "emas", "qanday", "qaysi",
    "nima", "nimalar", "qachon", "qayerda", "qancha", "necha", "kim", "har", "bir",
    "biror", "hech", "agar", "chunki", "ya'ni", "bo'yicha", "orqali", "ko'ra",
    "the", "of", "and", "in", "to", "a",
}


def tokenize(normalized_text: str) -> list[str]:
    """Normallashtirilgan matnni so'zlarga ajratadi."""
    return TOKEN_RE.findall(normalized_text)


def stem(token: str, prefix_len: int) -> str:
    """Juda sodda "o'zak": so'zning birinchi `prefix_len` harfi.

    O'zbek tili agglyutinativ: "maosh", "maoshni", "maoshning", "maoshlar" —
    hammasi bitta so'z. To'liq morfologik tahlilchi o'rniga birinchi 5 harfni
    olish turk tili tadqiqotlarida (o'xshash til) yaxshi natija bergan oddiy usul.
    Apostrof harf hisoblanmaydi, shuning uchun "o'qituvchi" -> "o'qitu".
    """
    letters = 0
    for i, ch in enumerate(token):
        if ch != "'":
            letters += 1
        if letters == prefix_len:
            return token[: i + 1]
    return token


def search_terms(normalized_text: str, prefix_len: int) -> list[str]:
    """BM25 uchun atamalar: so'zlarga ajratish + stop-so'zlarni olib tashlash + o'zak."""
    return [
        stem(t, prefix_len)
        for t in tokenize(normalized_text)
        if t not in STOPWORDS and (len(t) > 1 or t.isdigit())
    ]
