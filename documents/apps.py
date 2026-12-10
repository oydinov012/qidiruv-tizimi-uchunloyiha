from django.apps import AppConfig


class DocumentsConfig(AppConfig):
    """Hujjatlar ilovasi: yuklash, ro'yxat, o'chirish va fon rejimida qayta ishlash."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "documents"
    verbose_name = "Hujjatlar"

    def ready(self):
        # Ilova ishga tushganda fon ishchisini (worker thread) boshlaymiz.
        # Qaysi holatlarda boshlanmasligi worker.should_start_worker() ichida.
        from . import worker

        if worker.should_start_worker():
            worker.start_worker()
