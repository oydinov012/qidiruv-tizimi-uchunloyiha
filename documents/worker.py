"""
Fon ishchisi (background worker): yuklangan PDF'larni navbat bilan qayta ishlaydi.

Nega kerak: 100 sahifalik faylni vektorlash CPU'da bir necha daqiqa oladi.
Agar buni yuklash so'rovining o'zida qilsak, brauzer shuncha kutib qoladi.
Shuning uchun yuklash darhol tugaydi (holat: "navbatda"), og'ir ish esa
alohida oqimda (thread) bajariladi va holati bazaga yozib boriladi.

Navbat alohida tizimda (Celery/Redis) emas, to'g'ridan-to'g'ri bazada:
status="queued" bo'lgan hujjatlar — navbat. Bu hajm (6–7 fayl) uchun yetarli
va ishga tushirishni murakkablashtirmaydi.

Hujjat holatlari:
  navbatda -> ishlanmoqda (sahifa X/Y) -> tayyor | xato
"""
import logging
import os
import sys
import threading

import numpy as np
from django.conf import settings
from django.db import close_old_connections, transaction

from .chunking import chunk_pages
from .models import Chunk, Document
from .pdf_reader import extract_pages

logger = logging.getLogger(__name__)

_wake_up = threading.Event()   # yangi fayl kelganda ishchini darhol uyg'otish uchun
_thread: threading.Thread | None = None
_start_lock = threading.Lock()

NO_TEXT_ERROR = "matn topilmadi (skaner qilingan bo'lishi mumkin)"


class DocumentDeleted(Exception):
    """Qayta ishlash paytida foydalanuvchi hujjatni o'chirib yuborgan."""


# --- Ishga tushirish ----------------------------------------------------------

def should_start_worker() -> bool:
    """Ishchi faqat veb-server jarayonida ishlashi kerak.

    `migrate`, `test`, `shell` kabi buyruqlarda yoki boshqa skriptlarda u kerak emas.
    Ikki holatda ishga tushadi:
      * gunicorn ostida (Docker'da);
      * `manage.py runserver` da. Avtomatik qayta yuklash rejimida runserver ikki
        jarayon ochadi: kuzatuvchi (ota) va haqiqiy server (RUN_MAIN=true) —
        ishchi faqat ikkinchisida ishlaydi.
    """
    if not settings.WORKER_AUTOSTART or not sys.argv:
        return False
    program = os.path.basename(sys.argv[0])
    if "gunicorn" in program:
        return True
    if program == "manage.py" and len(sys.argv) > 1 and sys.argv[1] == "runserver":
        return "--noreload" in sys.argv or os.environ.get("RUN_MAIN") == "true"
    return False


def start_worker() -> None:
    global _thread
    with _start_lock:
        if _thread is None or not _thread.is_alive():
            # daemon=True: server to'xtaganda oqim ham to'xtaydi.
            _thread = threading.Thread(target=_run, name="document-worker", daemon=True)
            _thread.start()


def notify() -> None:
    """Navbatga yangi fayl qo'shilganini ishchiga bildiradi."""
    _wake_up.set()


# --- Asosiy sikl --------------------------------------------------------------

def _run() -> None:
    logger.info("Fon ishchisi ishga tushdi.")
    requeue_interrupted()
    _warm_up_models()
    while True:
        try:
            document = claim_next()
            if document is None:
                # Ish yo'q: yangi fayl kelguncha yoki 5 soniya kutamiz.
                _wake_up.wait(timeout=5)
                _wake_up.clear()
                continue
            process_document(document)
        except Exception:  # sikl hech qachon to'xtab qolmasligi kerak
            logger.exception("Fon ishchisida kutilmagan xato")
        finally:
            close_old_connections()


def requeue_interrupted() -> int:
    """Server o'chib qolganda chala qolgan fayllarni yana navbatga qo'yadi."""
    count = Document.objects.filter(status=Document.Status.PROCESSING).update(
        status=Document.Status.QUEUED, processed_pages=0
    )
    if count:
        logger.info("%s ta chala qolgan hujjat qayta navbatga qo'yildi.", count)
    return count


def _warm_up_models() -> None:
    """Modellarni oldindan yuklaymiz: birinchi qidiruv uzoq kutib qolmasin.

    Birinchi ishga tushishda bu modellarni internetdan yuklab olish degani.
    """
    from search import embeddings, reranker

    try:
        embeddings.get_model()
        if settings.USE_RERANKER:
            reranker.get_model()
    except Exception:
        logger.exception("Modelni yuklab bo'lmadi (internet yoki model nomini tekshiring)")


def claim_next() -> Document | None:
    """Navbatdagi eng eski hujjatni olib, holatini "ishlanmoqda" ga o'tkazadi."""
    with transaction.atomic():
        document = (
            Document.objects.filter(status=Document.Status.QUEUED).order_by("created_at").first()
        )
        if document is None:
            return None
        # Shart bilan yangilaymiz: agar boshqa jarayon allaqachon olgan bo'lsa, 0 qaytadi.
        updated = Document.objects.filter(pk=document.pk, status=Document.Status.QUEUED).update(
            status=Document.Status.PROCESSING, processed_pages=0, error_message=""
        )
    if not updated:
        return None
    document.refresh_from_db()
    return document


def _update(document: Document, **fields) -> None:
    """Hujjat maydonlarini yangilaydi; hujjat o'chirilgan bo'lsa DocumentDeleted ko'taradi.

    save() o'rniga update() ishlatamiz: o'chirilgan yozuvni qayta yaratib qo'ymaslik uchun.
    """
    if not Document.objects.filter(pk=document.pk).update(**fields):
        raise DocumentDeleted()
    for name, value in fields.items():
        setattr(document, name, value)


# --- Bitta hujjatni qayta ishlash ----------------------------------------------

def process_document(document: Document) -> None:
    from search import embeddings
    from search.index import delete_vectors, save_vectors
    from search.text_utils import normalize_text

    logger.info("Qayta ishlanmoqda: %s", document.title)
    try:
        # 1) PDF'dan sahifama-sahifa matn olish.
        try:
            pages = extract_pages(document.file.path)
        except Exception as exc:
            logger.warning("PDF o'qilmadi: %s (%s)", document.title, exc)
            _update(document, status=Document.Status.ERROR,
                    error_message="PDF faylni o'qib bo'lmadi (buzilgan yoki parol bilan himoyalangan)")
            return
        _update(document, page_count=len(pages))

        # 2) Bo'laklash. Matnli sahifa umuman bo'lmasa — xato (OCR qilmaymiz).
        chunks = chunk_pages(
            pages,
            target_words=settings.CHUNK_TARGET_WORDS,
            max_words=settings.CHUNK_MAX_WORDS,
            overlap_words=settings.CHUNK_OVERLAP_WORDS,
            min_words=settings.CHUNK_MIN_WORDS,
        )
        if not chunks:
            _update(document, status=Document.Status.ERROR, error_message=NO_TEXT_ERROR)
            return
        normalized = [normalize_text(c.text) for c in chunks]

        # 3) Vektorlash — eng uzoq bosqich. Kichik guruhlarda qilamiz va har
        #    guruhdan keyin "sahifa X/Y" ni yangilaymiz, foydalanuvchi jarayonni ko'rsin.
        batch = max(1, settings.EMBED_BATCH_SIZE * 2)
        parts = []
        for start in range(0, len(chunks), batch):
            parts.append(embeddings.embed_passages(normalized[start : start + batch]))
            last_page = chunks[min(start + batch, len(chunks)) - 1].page
            _update(document, processed_pages=last_page)

        vectors = np.vstack(parts)

        # 4) Saqlash: bo'laklar bazaga, vektorlar .npy faylga. Tranzaksiya
        #    ichida qilamiz: yo hammasi yoziladi, yo hech narsa.
        with transaction.atomic():
            Chunk.objects.filter(document=document).delete()
            Chunk.objects.bulk_create(
                Chunk(document=document, page=c.page, position=i, text=c.text, text_norm=n)
                for i, (c, n) in enumerate(zip(chunks, normalized))
            )
            save_vectors(document, vectors)
            _update(
                document,
                status=Document.Status.READY,
                processed_pages=len(pages),
                chunk_count=len(chunks),
            )
        logger.info("Tayyor: %s (%s bo'lak)", document.title, len(chunks))

    except DocumentDeleted:
        logger.info("Hujjat qayta ishlash paytida o'chirildi: %s", document.title)
        delete_vectors(document)
    except Exception as exc:
        logger.exception("Hujjatni qayta ishlashda xato: %s", document.title)
        try:
            _update(document, status=Document.Status.ERROR, error_message=str(exc)[:500])
        except DocumentDeleted:
            pass
