import unittest

from dialect import emiratize, msa_score
from normalize import contains_phrase, normalize_transcript, tokenize

class TextDemoTests(unittest.TestCase):
    def test_common_gulf_wording(self):
        self.assertEqual(emiratize("الجو حار جداً الآن"), "الجو حار وايد الحين")

    def test_no_mid_word_replacement(self):
        self.assertEqual(emiratize("سورة الملك"), "سورة الملك")

    def test_preserve_local_speech(self):
        text = "شو موجود عندج في البيت يمّه؟"
        self.assertEqual(emiratize(text), text)
        self.assertEqual(msa_score(text), 0)

    def test_normalize_transcription(self):
        self.assertEqual(normalize_transcript("شخبارتش يمه"), "شخبارج يمه")

    def test_word_matching(self):
        self.assertFalse(contains_phrase(tokenize("نهاية"), "اية"))
