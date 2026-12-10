from django.test import SimpleTestCase

from documents.chunking import chunk_page, chunk_pages, split_sentences
from documents.pdf_reader import PageText, join_lines, remove_headers_and_footers


def make_text(n_sentences, words_per_sentence=10):
    return " ".join(
        " ".join(f"so'z{i}_{j}" for j in range(words_per_sentence - 1)) + f" oxiri{i}."
        for i in range(n_sentences)
    ).replace(" so'z", " So'z")  # gaplar katta harf bilan boshlansin


class SplitSentencesTests(SimpleTestCase):
    def test_splits_on_sentence_end_and_paragraph(self):
        text = "Birinchi gap. Ikkinchi gap! Uchinchi?\n\nYangi xatboshi"
        self.assertEqual(split_sentences(text),
                         ["Birinchi gap.", "Ikkinchi gap!", "Uchinchi?", "Yangi xatboshi"])

    def test_does_not_split_lowercase_after_dot(self):
        self.assertEqual(len(split_sentences("Masalan, 3.5 foiz va h.k. qolgan.")), 1)


class ChunkPageTests(SimpleTestCase):
    def test_short_page_is_one_chunk(self):
        chunks = chunk_page(5, "Qisqa sahifa. Ikki gap.")
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0].page, 5)

    def test_chunk_sizes_and_overlap(self):
        text = make_text(100)  # 1000 so'z
        chunks = chunk_page(1, text, target_words=200, max_words=250, overlap_words=40, min_words=60)
        self.assertGreater(len(chunks), 3)
        for c in chunks:
            self.assertLessEqual(len(c.text.split()), 250 + 60)
        # Qo'shni bo'laklar umumiy gap(lar)ga ega bo'lishi kerak.
        for a, b in zip(chunks, chunks[1:]):
            last_sentence = a.text.split(". ")[-1]
            self.assertIn(last_sentence.rstrip("."), b.text)
        # Hech bir gap yo'qolmasligi kerak.
        joined = " ".join(c.text for c in chunks)
        for i in range(100):
            self.assertIn(f"oxiri{i}.", joined)

    def test_very_long_sentence_is_split(self):
        text = " ".join(f"w{i}" for i in range(600))  # nuqtasiz 600 so'z
        chunks = chunk_page(1, text, max_words=250)
        self.assertTrue(all(len(c.text.split()) <= 250 + 60 for c in chunks))

    def test_chunks_never_cross_pages(self):
        pages = [PageText(1, make_text(30)), PageText(2, ""), PageText(3, make_text(5))]
        chunks = chunk_pages(pages)
        self.assertEqual({c.page for c in chunks}, {1, 3})


class PdfCleaningTests(SimpleTestCase):
    def test_hyphenated_line_break_is_joined(self):
        self.assertEqual(join_lines("ish haqini hisob-\nlash tartibi"), "ish haqini hisoblash tartibi")

    def test_repeated_header_and_page_numbers_removed(self):
        bodies = ["Birinchi", "Ikkinchi", "Uchinchi", "To'rtinchi", "Beshinchi", "Oltinchi"]
        pages = [[f"Mehnat kodeksi — {i}", f"{body} sahifa matni.", str(i)]
                 for i, body in enumerate(bodies, start=1)]
        cleaned = remove_headers_and_footers(pages)
        self.assertEqual(cleaned[0], ["Birinchi sahifa matni."])
        self.assertEqual(cleaned[5], ["Oltinchi sahifa matni."])
