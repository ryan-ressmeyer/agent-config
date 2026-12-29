# /// script
# requires-python = ">=3.11"
# ///
"""Guard the text and audio boundaries without importing Torch or fetching weights."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

SPEECH = Path(__file__).resolve().parents[1] / "scripts" / "speech"
sys.path.insert(0, str(SPEECH))
from kokoro_engine import phoneme_chunks, speak


class Pipeline:
    model = SimpleNamespace(vocab=dict.fromkeys("abc "))

    def __init__(self, parts):
        self.tokens = [SimpleNamespace(text=word, phonemes=ps) for word, ps in parts]
        self.calls = []

    def g2p(self, text):
        return None, self.tokens

    def en_tokenize(self, tokens):
        for token in tokens:
            yield token.text, token.phonemes, [token]

    def generate_from_tokens(self, ps, voice, speed):
        self.calls.append((ps, voice, speed))
        yield SimpleNamespace(audio=ps)


class EngineTests(unittest.TestCase):
    def test_submit_every_chunk_in_order_at_the_requested_speed(self):
        pipe = Pipeline([("one", "aa"), ("half", "bc"), ("more", "c")])
        audio = speak(pipe, "pack", 0.95, "one half more", encode=str.encode)
        self.assertEqual(audio, b"aabcc")
        self.assertEqual(pipe.calls, [(s, "pack", 0.95) for s in ("aa", "bc", "c")])

    def test_never_accept_silent_losses_or_truncate_long_tokens(self):
        for parts in [
            [("two", "aa")],
            [("two", "aa"), ("words", "")],
            [("two words", "z")],
            [("two words", "a" * 511)],
        ]:
            with self.subTest(parts=parts), self.assertRaises(ValueError):
                list(phoneme_chunks(Pipeline(parts), "two words"))

    def test_catch_dropped_units_and_unsafe_math(self):
        for phrase in ["$5000", "2<4", "1/100", "r²", "−3.14"]:
            with self.subTest(phrase=phrase), self.assertRaises(ValueError):
                list(phoneme_chunks(Pipeline([(phrase, "ab")]), phrase))

    def test_fail_on_missing_audio_in_middle_of_passage(self):
        pipe = Pipeline([("one", "aa"), ("two", "bc"), ("three", "c")])
        pipe.generate_from_tokens = lambda ps, **kw: (
            [] if ps == "bc" else [SimpleNamespace(audio=ps)]
        )
        with self.assertRaises(ValueError):
            speak(pipe, "pack", 1, "one two three", encode=str.encode)
