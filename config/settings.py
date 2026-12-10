"""
Loyiha sozlamalari.

Muhim qiymatlarning hammasi muhit o'zgaruvchilari (environment variables)
orqali o'zgartiriladi, shuning uchun kodni o'zgartirmasdan modelni
almashtirish yoki reranker'ni o'chirish mumkin (.env.example'ga qarang).
"""
import os
from pathlib import Path


def env_bool(name: str, default: bool) -> bool:
    """Muhit o'zgaruvchisini mantiqiy qiymatga aylantiradi ("1", "true", "ha" -> True)."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "ha", "on"}


BASE_DIR = Path(__file__).resolve().parent.parent

# Ish vaqtida yaratiladigan hamma narsa (baza, PDF'lar, vektorlar) shu papkada.
# Docker'da bu papka volume'ga ulanadi, shuning uchun konteyner qayta
# yaratilganda ham ma'lumotlar yo'qolmaydi.
DATA_DIR = Path(os.environ.get("DATA_DIR", BASE_DIR / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# --- Django asosiy sozlamalari -------------------------------------------

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    # Faqat lokal ishlatish uchun. Internetga ochiq serverda .env orqali almashtiring.
    "dev-only-insecure-key-change-me",
)
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "*").split(",")
CSRF_TRUSTED_ORIGINS = [
    o for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o
]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "documents",
    "search",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
# Login yo'q, shuning uchun sessiya o'rniga xabarlar cookie'da saqlanadi.
MESSAGE_STORAGE = "django.contrib.messages.storage.cookie.CookieStorage"

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": DATA_DIR / "db.sqlite3",
        # Fon ishchisi va veb-so'rovlar bir vaqtda yozganda "database is locked"
        # xatosi chiqmasligi uchun biroz kutish vaqti beramiz.
        "OPTIONS": {"timeout": 20},
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "uz"
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

MEDIA_ROOT = DATA_DIR / "media"
MEDIA_URL = "media/"

# Yuklanadigan fayl hajmi chegarasi (topshiriqda 100 sahifagacha deyilgan).
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "50"))
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_MB * 1024 * 1024

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "%(asctime)s %(levelname)s %(name)s: %(message)s"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}

# --- Qidiruv sozlamalari -------------------------------------------------

# Embedding modeli. Muqobil: "intfloat/multilingual-e5-base" (yengilroq).
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "BAAI/bge-m3")
# Cross-encoder reranker modeli.
RERANKER_MODEL = os.environ.get("RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
# Reranker'ni o'chirsa: tezroq, foiz esa kosinus o'xshashlikdan olinadi.
USE_RERANKER = env_bool("USE_RERANKER", True)

# Model bir martada qancha token o'qiydi. Bo'laklar ~250 so'z, bu ~400-500 token.
MAX_SEQ_LENGTH = int(os.environ.get("MAX_SEQ_LENGTH", "512"))
EMBED_BATCH_SIZE = int(os.environ.get("EMBED_BATCH_SIZE", "8"))
RERANK_BATCH_SIZE = int(os.environ.get("RERANK_BATCH_SIZE", "8"))

# Vektorlar saqlanadigan papka (har bir hujjat uchun bitta .npy fayl).
VECTORS_DIR = DATA_DIR / "vectors"

# Qidiruv bosqichlari: qancha nomzod olinadi.
DENSE_TOP_K = 50       # ma'no bo'yicha (embedding) nomzodlar
BM25_TOP_K = 50        # kalit so'z bo'yicha (BM25) nomzodlar
RRF_K = 60             # RRF formulasidagi k doimiysi (standart qiymat)
RERANK_TOP_K = int(os.environ.get("RERANK_TOP_K", "30"))  # reranker'ga beriladigan nomzodlar
RESULTS_COUNT = 10     # foydalanuvchiga ko'rsatiladigan natijalar

# Bo'laklash (chunking) parametrlari, so'zlarda.
CHUNK_TARGET_WORDS = 200
CHUNK_MAX_WORDS = 250
CHUNK_OVERLAP_WORDS = 40
CHUNK_MIN_WORDS = 60   # bundan kichik oxirgi bo'lak oldingisiga qo'shib yuboriladi

# BM25 uchun so'z o'zagini olishda so'zning nechta birinchi harfi olinadi
# (o'zbek tili qo'shimchalar tili: "maoshni", "maoshning" -> "maosh").
BM25_PREFIX_LEN = 5

# Fon ishchisini avtomatik ishga tushirish (testlarda o'chiriladi).
WORKER_AUTOSTART = env_bool("WORKER_AUTOSTART", True)
