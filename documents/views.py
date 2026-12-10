"""Hujjatlar bilan ishlovchi sahifalar: yuklash, o'chirish, holat va PDF'ni ko'rish."""
from django.contrib import messages
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from search import models_state

from . import worker
from .forms import UploadForm
from .models import Document


def _back(request):
    """Amaldan keyin foydalanuvchini kelgan sahifasiga qaytaradi (xavfsiz tarzda)."""
    target = request.POST.get("next") or "/"
    if not url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        target = "/"
    return redirect(target)


@require_GET
def document_list(request):
    """Faqat hujjatlar boshqaruvi sahifasi (asosiy sahifada ham shu panel bor)."""
    return render(request, "documents/list.html", {
        "documents": Document.objects.all(),
        "upload_form": UploadForm(),
    })


@require_POST
def upload(request):
    """Bir yoki bir nechta PDF'ni qabul qiladi va navbatga qo'yadi."""
    form = UploadForm(request.POST, request.FILES)
    if not form.is_valid():
        for error in form.errors.get("files", []):
            messages.error(request, error)
        return _back(request)

    for f in form.cleaned_data["files"]:
        Document.objects.create(title=f.name, file=f)  # holat avtomatik "navbatda"
    worker.notify()  # fon ishchisini uyg'otamiz
    messages.success(request, f"{len(form.cleaned_data['files'])} ta fayl yuklandi va navbatga qo'yildi.")
    return _back(request)


@require_POST
def delete(request, pk):
    """Hujjatni, uning PDF faylini, bo'laklari va vektorlarini o'chiradi."""
    from search.index import delete_vectors

    document = get_object_or_404(Document, pk=pk)
    title = document.title
    delete_vectors(document)
    document.file.delete(save=False)
    document.delete()  # bo'laklar CASCADE orqali o'zi o'chadi
    messages.success(request, f"«{title}» o'chirildi.")
    return _back(request)


@require_GET
def status(request):
    """Brauzer har 2 soniyada so'raydigan JSON: fayllar va modellar holati."""
    docs = [
        {
            "id": d.pk,
            "status": d.status,
            "status_text": d.status_text,
            "pending": d.is_pending,
            "page_count": d.page_count,
            "chunk_count": d.chunk_count,
        }
        for d in Document.objects.all()
    ]
    return JsonResponse({"documents": docs, "models": models_state.get_state()})


@require_GET
def view_pdf(request, pk):
    """PDF'ni brauzerda ochadi. Havola oxiridagi #page=N ni brauzer o'zi tushunadi."""
    document = get_object_or_404(Document, pk=pk)
    try:
        handle = document.file.open("rb")
    except FileNotFoundError:
        raise Http404("Fayl topilmadi")
    response = FileResponse(handle, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{document.pk}.pdf"'
    return response
