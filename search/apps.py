from django.apps import AppConfig


class SearchConfig(AppConfig):
    """Qidiruv ilovasi: normallashtirish, embedding, BM25, RRF, reranker va qidiruv sahifasi."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "search"
    verbose_name = "Qidiruv"
