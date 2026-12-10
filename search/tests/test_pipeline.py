"""
To'liq jarayon testi: PDF yuklash -> qayta ishlash -> qidiruv -> natijalar sahifasi.

Haqiqiy neyron modellar (GB'lab) testda yuklanmaydi: ularning o'rniga
so'z o'zaklarini hash qilib vektor yasaydigan "soxta" model ishlatiladi.
Shunda testlar soniyalarda o'tadi va internet talab qilmaydi.
"""
import shutil
import tempfile
from pathlib import Path
from unittest import mock

import numpy as np
import pymupdf
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from documents import worker
from documents.models import Document
from search import engine
from search.text_utils import search_terms

DIM = 64


def fake_vector(text: str) -> np.ndarray:
    v = np.zeros(DIM, dtype=np.float32)
    for t in search_terms(text, 5):
        v[hash(t) % DIM] += 1
    n = np.linalg.norm(v)
    return v / n if n else v


def fake_embed_passages(texts):
    return np.vstack([fake_vector(t) for t in texts])


def fake_rerank(query, passages):
    # So'rov va matndagi umumiy o'zaklar soni — "logit" sifatida.
    q = set(search_terms(query, 5))
    return np.array([len(q & set(search_terms(p, 5))) * 2.0 - 1.0 for p in passages])


def make_pdf(pages: list[str]) -> bytes:
    pdf = pymupdf.open()
    for text in pages:
        page = pdf.new_page()
        page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), text, fontsize=11)
    data = pdf.tobytes()
    pdf.close()
    return data


TMP = Path(tempfile.mkdtemp())


@override_settings(MEDIA_ROOT=TMP / "media", VECTORS_DIR=TMP / "vectors")
@mock.patch("search.embeddings.embed_passages", side_effect=fake_embed_passages)
@mock.patch("search.embeddings.embed_query", side_effect=fake_vector)
@mock.patch("search.reranker.score", side_effect=fake_rerank)
class PipelineTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP, ignore_errors=True)

    def upload(self, name, pages):
        f = SimpleUploadedFile(name, make_pdf(pages), content_type="application/pdf")
        return self.client.post("/hujjatlar/yuklash/", {"files": [f]})

    def process_all(self):
        while (doc := worker.claim_next()) is not None:
            worker.process_document(doc)

    def test_upload_process_and_search(self, *_):
        response = self.upload("mehnat.pdf", [
            "Ta'til haqida. Xodimga har yili kamida 21 kunlik ta'til beriladi.",
            "Maosh hisoblash tartibi. Xodimning maoshi ishlagan soatlariga qarab hisoblanadi.",
        ])
        self.assertEqual(response.status_code, 302)
        doc = Document.objects.get()
        self.assertEqual(doc.status, Document.Status.QUEUED)

        self.process_all()
        doc.refresh_from_db()
        self.assertEqual(doc.status, Document.Status.READY, doc.error_message)
        self.assertEqual(doc.page_count, 2)
        self.assertTrue(doc.vectors_path.exists())

        # Kirill yozuvidagi so'rov lotin matnni topishi kerak.
        result = engine.search("маош қандай ҳисобланади")
        self.assertTrue(result.results)
        top = result.results[0]
        self.assertEqual(top.page, 2)
        self.assertEqual(top.document_title, "mehnat.pdf")
        # Foizlar kamayish tartibida.
        percents = [r.percent for r in result.results]
        self.assertEqual(percents, sorted(percents, reverse=True))

        page = self.client.get("/", {"q": "maosh hisoblash"})
        self.assertContains(page, "2-sahifa")
        self.assertContains(page, "<mark>")
        self.assertContains(page, f"/hujjatlar/{doc.pk}/pdf/#page=2")

    def test_filter_by_document(self, *_):
        self.upload("a.pdf", ["Maosh haqida matn."])
        self.upload("b.pdf", ["Maosh haqida boshqa matn."])
        self.process_all()
        b = Document.objects.get(title="b.pdf")
        result = engine.search("maosh", document_ids=[b.pk])
        self.assertTrue(result.results)
        self.assertTrue(all(r.document_id == b.pk for r in result.results))

    def test_cosine_percent_when_reranker_off(self, *_):
        self.upload("a.pdf", ["Maosh hisoblash tartibi."])
        self.process_all()
        result = engine.search("maosh hisoblash", use_reranker=False)
        self.assertFalse(result.used_reranker)
        self.assertTrue(0 <= result.results[0].percent <= 100)

    def test_pdf_without_text_gets_error_status(self, *_):
        self.upload("skaner.pdf", ["", ""])
        self.process_all()
        doc = Document.objects.get()
        self.assertEqual(doc.status, Document.Status.ERROR)
        self.assertIn("matn topilmadi", doc.status_text)

    def test_non_pdf_rejected(self, *_):
        f = SimpleUploadedFile("x.pdf", b"bu pdf emas", content_type="application/pdf")
        self.client.post("/hujjatlar/yuklash/", {"files": [f]})
        self.assertFalse(Document.objects.exists())

    def test_delete_removes_everything(self, *_):
        self.upload("a.pdf", ["Maosh."])
        self.process_all()
        doc = Document.objects.get()
        path = doc.vectors_path
        self.client.post(f"/hujjatlar/{doc.pk}/ochirish/")
        self.assertFalse(Document.objects.exists())
        self.assertFalse(path.exists())
        self.assertEqual(engine.search("maosh").results, [])

    def test_requeue_interrupted(self, *_):
        self.upload("a.pdf", ["Matn."])
        Document.objects.update(status=Document.Status.PROCESSING)
        self.assertEqual(worker.requeue_interrupted(), 1)
        self.assertEqual(Document.objects.get().status, Document.Status.QUEUED)

    def test_status_endpoint(self, *_):
        self.upload("a.pdf", ["Matn."])
        data = self.client.get("/hujjatlar/holat/").json()
        self.assertEqual(data["documents"][0]["status"], "queued")
        self.assertTrue(data["documents"][0]["pending"])
