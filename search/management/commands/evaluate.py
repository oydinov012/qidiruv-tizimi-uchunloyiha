"""
Qidiruv sifatini o'lchash:  python manage.py evaluate eval/savollar.json

Fayl formati (JSON ro'yxat):
  [
    {"query": "ish haqi qanday hisoblanadi", "file": "mehnat_kodeksi.pdf", "pages": [45, 46]},
    ...
  ]
"file" — hujjat nomi (yoki uning bir qismi), "pages" — to'g'ri javob turgan sahifa(lar).

Metrikalar:
  Hit@1  — to'g'ri sahifa birinchi o'rinda chiqqan savollar ulushi;
  Hit@3, Hit@10 — to'g'ri sahifa birinchi 3 / 10 natija ichida;
  MRR    — o'rtacha 1/o'rin (1-o'rin = 1.0, 2-o'rin = 0.5, topilmasa = 0).
Reranker bilan va reranker'siz natijalarni yonma-yon ko'rsatadi, shunda
reranker qancha foyda berayotgani raqamda ko'rinadi.
"""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from search import engine


def first_correct_rank(results, file_part: str, pages: set[int]) -> int | None:
    """To'g'ri natija nechanchi o'rinda (1 dan boshlab); topilmasa None."""
    for rank, r in enumerate(results, start=1):
        if file_part.lower() in r.document_title.lower() and r.page in pages:
            return rank
    return None


def metrics(ranks: list[int | None]) -> dict:
    n = len(ranks) or 1
    return {
        "Hit@1": sum(1 for r in ranks if r and r <= 1) / n,
        "Hit@3": sum(1 for r in ranks if r and r <= 3) / n,
        "Hit@10": sum(1 for r in ranks if r and r <= 10) / n,
        "MRR": sum(1 / r for r in ranks if r) / n,
    }


class Command(BaseCommand):
    help = "Savollar fayli bo'yicha qidiruv aniqligini o'lchaydi."

    def add_arguments(self, parser):
        parser.add_argument("questions", help="JSON fayl yo'li")

    def handle(self, *args, **options):
        path = Path(options["questions"])
        if not path.exists():
            raise CommandError(f"Fayl topilmadi: {path}")
        questions = json.loads(path.read_text(encoding="utf-8"))

        modes = [("reranker'siz", False)]
        if settings.USE_RERANKER:
            modes.append(("reranker bilan", True))

        summary = {}
        for label, use_reranker in modes:
            self.stdout.write(self.style.MIGRATE_HEADING(f"\n=== {label} ==="))
            ranks = []
            for q in questions:
                response = engine.search(q["query"], use_reranker=use_reranker)
                rank = first_correct_rank(response.results, q["file"], set(q["pages"]))
                ranks.append(rank)
                top = response.results[0] if response.results else None
                top_text = f"{top.document_title} s.{top.page} ({top.percent}%)" if top else "—"
                self.stdout.write(f"[{rank or '-':>2}] {q['query'][:60]:<60} | 1-natija: {top_text}")
            summary[label] = metrics(ranks)

        self.stdout.write(self.style.MIGRATE_HEADING("\n=== Xulosa ==="))
        for label, m in summary.items():
            line = "  ".join(f"{k}={v:.2f}" for k, v in m.items())
            self.stdout.write(f"{label:<16} {line}")
