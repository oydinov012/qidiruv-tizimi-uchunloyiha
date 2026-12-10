"""
Modellarni oldindan yuklab olish:  python manage.py download_models

Majburiy emas: server ishga tushganda modellar baribir avtomatik yuklanadi.
Lekin internet faqat o'rnatish paytida bo'lsa yoki jarayonni terminalda
ko'rish qulay bo'lsa, shu buyruqni bir marta ishga tushirish mumkin.
"""
from django.conf import settings
from django.core.management.base import BaseCommand

from search import embeddings, reranker


class Command(BaseCommand):
    help = "Embedding va reranker modellarini yuklab oladi (keshda bo'lsa — tez o'tadi)."

    def handle(self, *args, **options):
        self.stdout.write(f"Embedding modeli: {settings.EMBEDDING_MODEL}")
        embeddings.get_model()
        if settings.USE_RERANKER:
            self.stdout.write(f"Reranker: {settings.RERANKER_MODEL}")
            reranker.get_model()
        self.stdout.write(self.style.SUCCESS("Modellar tayyor."))
