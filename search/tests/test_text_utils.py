from django.test import SimpleTestCase

from search.text_utils import cyrillic_to_latin, normalize_text, search_terms, stem, tokenize


class NormalizeTests(SimpleTestCase):
    def test_apostrophe_variants_become_same(self):
        variants = ["o‘zbek", "o'zbek", "oʻzbek", "o`zbek", "o’zbek", "Oʻzbek"]
        self.assertEqual({normalize_text(v) for v in variants}, {"o'zbek"})

    def test_cyrillic_to_latin(self):
        self.assertEqual(normalize_text("Маош қандай ҳисобланади"), "maosh qanday hisoblanadi")
        self.assertEqual(normalize_text("Ўзбекистон"), "o'zbekiston")
        self.assertEqual(normalize_text("ғалаба"), "g'alaba")

    def test_ye_and_ts_rules(self):
        self.assertEqual(cyrillic_to_latin("ер"), "yer")        # so'z boshida "ye"
        self.assertEqual(cyrillic_to_latin("келди"), "keldi")   # undoshdan keyin "e"
        self.assertEqual(cyrillic_to_latin("лицей"), "litsey")  # unlidan keyin "ts"
        self.assertEqual(cyrillic_to_latin("цирк"), "sirk")

    def test_whitespace_collapsed(self):
        self.assertEqual(normalize_text("  ish   haqi \n hisobi "), "ish haqi hisobi")


class TokenizeTests(SimpleTestCase):
    def test_apostrophe_kept_inside_word(self):
        self.assertEqual(tokenize("o'zbek tili, tog' va ma'no."), ["o'zbek", "tili", "tog'", "va", "ma'no"])

    def test_stem_ignores_apostrophe_in_length(self):
        self.assertEqual(stem("maoshning", 5), "maosh")
        self.assertEqual(stem("o'qituvchi", 5), "o'qitu")
        self.assertEqual(stem("ish", 5), "ish")

    def test_search_terms_drop_stopwords(self):
        self.assertEqual(search_terms("maosh va ish haqi", 5), ["maosh", "ish", "haqi"])

    def test_suffixes_share_stem(self):
        a = search_terms(normalize_text("maoshni"), 5)
        b = search_terms(normalize_text("МАОШНИНГ"), 5)
        self.assertEqual(a, b)
