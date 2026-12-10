"""
Ma'lumotlar bazasi jadvallari.

Document — yuklangan PDF fayl va uning qayta ishlash holati.
Chunk    — hujjatdan kesib olingan matn bo'lagi (qidiruv aynan shu bo'laklar ustida ishlaydi).
"""
from django.conf import settings
from django.db import models


class Document(models.Model):
    class Status(models.TextChoices):
        # Bazada inglizcha kod saqlanadi, foydalanuvchiga o'zbekcha nom ko'rsatiladi.
        QUEUED = "queued", "navbatda"
        PROCESSING = "processing", "ishlanmoqda"
        READY = "ready", "tayyor"
        ERROR = "error", "xato"

    title = models.CharField("fayl nomi", max_length=255)
    file = models.FileField("PDF fayl", upload_to="pdfs/")
    status = models.CharField(
        "holat", max_length=20, choices=Status.choices, default=Status.QUEUED, db_index=True
    )
    page_count = models.PositiveIntegerField("sahifalar soni", default=0)
    # Qayta ishlash jarayonida nechta sahifa tayyor bo'lgani ("sahifa X/Y" uchun).
    processed_pages = models.PositiveIntegerField(default=0)
    chunk_count = models.PositiveIntegerField("bo'laklar soni", default=0)
    error_message = models.TextField("xato matni", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    @property
    def is_ready(self) -> bool:
        return self.status == self.Status.READY

    @property
    def is_pending(self) -> bool:
        """Hali qayta ishlanayotgan bo'lsa True (sahifa holatni so'rab turishi uchun)."""
        return self.status in (self.Status.QUEUED, self.Status.PROCESSING)

    @property
    def status_text(self) -> str:
        """Foydalanuvchiga ko'rinadigan holat matni, masalan: 'ishlanmoqda (sahifa 12/80)'."""
        if self.status == self.Status.PROCESSING and self.page_count:
            return f"ishlanmoqda (sahifa {self.processed_pages}/{self.page_count})"
        if self.status == self.Status.ERROR and self.error_message:
            return f"xato: {self.error_message}"
        return self.get_status_display()

    @property
    def vectors_path(self):
        """Shu hujjat bo'laklarining vektorlari saqlanadigan .npy fayl yo'li."""
        return settings.VECTORS_DIR / f"doc_{self.pk}.npy"


class Chunk(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    # Sahifa raqami 1 dan boshlanadi (foydalanuvchi ko'radigan raqam).
    page = models.PositiveIntegerField()
    # Hujjat ichidagi tartib raqami. Bu raqam .npy matritsadagi qator raqamiga teng:
    # chunk.position == i bo'lsa, uning vektori vectors[i].
    position = models.PositiveIntegerField()
    # Asl matn: foydalanuvchiga aynan shu ko'rsatiladi (kirill bo'lsa kirillcha).
    text = models.TextField()
    # Normallashtirilgan matn: lotin yozuvi, kichik harf, bir xil apostrof.
    # Embedding, BM25 va reranker shu matn bilan ishlaydi.
    text_norm = models.TextField()

    class Meta:
        ordering = ["document_id", "position"]
        constraints = [
            models.UniqueConstraint(fields=["document", "position"], name="unique_chunk_position")
        ]

    def __str__(self):
        return f"{self.document.title} — {self.page}-sahifa"
