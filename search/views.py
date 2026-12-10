"""Asosiy sahifa: markazda qidiruv maydoni, natijalar va hujjatlar paneli."""
import logging

from django.conf import settings
from django.shortcuts import render
from django.views.decorators.http import require_GET

from documents.forms import UploadForm
from documents.models import Document

from . import engine, models_state
from .highlight import build_snippet

logger = logging.getLogger(__name__)

MATCH_LABELS = {
    engine.MATCH_BOTH: "ma'no + kalit so'z",
    engine.MATCH_SEMANTIC: "ma'no bo'yicha",
    engine.MATCH_KEYWORD: "kalit so'z bo'yicha",
}
MAX_QUERY_LENGTH = 500


def _parse_ids(values: list[str]) -> list[int]:
    return [int(v) for v in values if v.isdigit()]


@require_GET
def index(request):
    query = request.GET.get("q", "").strip()[:MAX_QUERY_LENGTH]
    selected_ids = _parse_ids(request.GET.getlist("doc"))
    # Reranker'ni bitta so'rov uchun o'chirib solishtirish imkoniyati (?rerank=0).
    use_reranker = settings.USE_RERANKER and request.GET.get("rerank", "1") != "0"

    documents = list(Document.objects.all())
    ready_documents = [d for d in documents if d.is_ready]
    context = {
        "query": query,
        "documents": documents,
        "ready_documents": ready_documents,
        "selected_ids": selected_ids,
        "upload_form": UploadForm(),
        "reranker_available": settings.USE_RERANKER,
        "use_reranker": use_reranker,
        "response": None,
        "error": None,
    }

    if query:
        if not ready_documents:
            context["error"] = "Qidiruvga tayyor hujjat yo'q. Avval PDF yuklang va «tayyor» bo'lishini kuting."
        elif models_state.is_loading():
            context["error"] = "Modellar hali yuklanmoqda. Bir ozdan keyin qayta urinib ko'ring."
        else:
            try:
                response = engine.search(query, document_ids=selected_ids or None,
                                         use_reranker=use_reranker)
            except Exception:
                logger.exception("Qidiruvda xato")
                context["error"] = "Qidiruvda xato yuz berdi. Server loglarini tekshiring."
            else:
                for r in response.results:
                    r.snippet = build_snippet(r.text, query)
                    r.match_label = MATCH_LABELS[r.match_type]
                context["response"] = response

    return render(request, "search/index.html", context)
