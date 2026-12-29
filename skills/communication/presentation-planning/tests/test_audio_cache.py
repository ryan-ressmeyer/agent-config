# /// script
# requires-python = ">=3.11"
# ///
"""Exercise the per-event speech cache without a synthesis model."""

import os
import stat
import sys
import tempfile
import unittest
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

SKILL = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL / "scripts"))
from speech.audio_cache import AudioCache
from speech.passages import SAMPLE_RATE, SAMPLE_WIDTH

PCM = b"\x01\x00\x02\x00"


class AudioCacheTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "audio-cache"
        self.profile = {"engine": "kokoro", "revision": "test", "voice": "af_heart", "speed": 1}
        self.cache = AudioCache(self.root, self.profile)

    def test_warm_instance_reuses_a_real_wav_without_resynthesizing(self):
        spoken = []
        text = "Speech to cache."

        def synthesize(speech):
            spoken.append(speech)
            return PCM

        key, pcm, hit = self.cache.fetch(text, synthesize)
        self.assertRegex(key, r"^[0-9a-f]{64}$")
        self.assertEqual((pcm, hit), (PCM, False))
        self.assertEqual(
            AudioCache(self.root, self.profile).fetch(text, synthesize), (key, PCM, True)
        )
        self.assertEqual(spoken, [text])
        path = self.root / f"{key}.wav"
        with wave.open(str(path), "rb") as audio:
            self.assertEqual(audio.getparams()[:4], (1, SAMPLE_WIDTH, SAMPLE_RATE, 2))
            self.assertEqual(audio.readframes(2), PCM)
        self.assertNotIn(text.encode(), path.read_bytes())

    def test_key_uses_exact_text_and_a_snapshot_of_the_whole_profile(self):
        text = "Already expanded."
        settings = {"phonemes": ["en", "us"]}
        profile = self.profile | {"settings": settings}
        cache = AudioCache(self.root, profile)
        key, _, _ = cache.fetch(text, lambda _: PCM)
        reordered = dict(reversed(list(profile.items())))
        self.assertEqual(AudioCache(self.root, reordered).fetch(text, None), (key, PCM, True))

        for field, value in (
            ("engine", "new-engine"),
            ("revision", "new-revision"),
            ("voice", "am_michael"),
            ("speed", 1.2),
            ("settings", {"phonemes": ["en", "uk"]}),
        ):
            with self.subTest(field=field):
                variant = AudioCache(self.root, profile | {field: value})
                other, _, hit = variant.fetch(text, lambda _: PCM)
                self.assertFalse(hit)
                self.assertNotEqual(other, key)
        other, _, hit = cache.fetch(f"{text} ", lambda _: PCM)
        self.assertFalse(hit)
        self.assertNotEqual(other, key)
        settings["phonemes"].append("new")
        self.assertEqual(cache.fetch(text, None), (key, PCM, True))

    def test_corrupt_or_mismatched_payloads_regenerate_only_their_entry(self):
        text = "First."
        key, _, _ = self.cache.fetch(text, lambda _: PCM)
        other_key, _, _ = self.cache.fetch("Second.", lambda _: PCM)
        path = self.root / f"{key}.wav"
        good = path.read_bytes()
        other = (self.root / f"{other_key}.wav").read_bytes()
        variants = {
            "non-WAV": b"not even a WAV",
            "truncated": good[:-1],
            "changed sample": good.replace(PCM, b"\x08\x00\x09\x00"),
            "different speech key": other,
        }
        for cause, corrupted in variants.items():
            with self.subTest(cause=cause):
                path.write_bytes(corrupted)
                with self.assertRaisesRegex(ValueError, f"speech cache miss.*{key}"):
                    self.cache.fetch(text, None)
                self.assertEqual(path.read_bytes(), corrupted)
                self.assertEqual(self.cache.fetch(text, lambda _: PCM), (key, PCM, False))
                self.assertEqual(self.cache.fetch(text, None), (key, PCM, True))
                self.assertEqual((self.root / f"{other_key}.wav").read_bytes(), other)

    def test_missing_read_only_lookup_does_not_create_directories(self):
        with self.assertRaisesRegex(ValueError, "speech cache miss"):
            self.cache.fetch("Missing.", None)
        self.assertFalse(self.root.exists())

    def test_invalid_or_failed_synthesis_leaves_a_later_run_free_to_retry(self):
        def crash(_):
            raise RuntimeError("engine failed")

        for pcm in (b"", b"\x01", "not PCM"):
            with self.subTest(pcm=pcm), self.assertRaisesRegex(ValueError, "PCM"):
                self.cache.fetch("Speech.", lambda _, pcm=pcm: pcm)
        with self.assertRaisesRegex(RuntimeError, "engine failed"):
            self.cache.fetch("Speech.", crash)
        self.assertFalse(self.root.exists())
        key, _, hit = self.cache.fetch("Speech.", lambda _: PCM)
        self.assertFalse(hit)
        self.assertEqual(self.cache.fetch("Speech.", None), (key, PCM, True))

    def test_cache_creates_private_directories_and_files(self):
        nested = self.root / "nested"
        key, _, _ = AudioCache(nested, self.profile).fetch("Speech.", lambda _: PCM)
        for directory in (self.root, nested):
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE((nested / f"{key}.wav").stat().st_mode), 0o600)

    def test_rejects_a_cache_directory_writable_by_other_users(self):
        self.root.mkdir()
        self.root.chmod(0o777)
        with self.assertRaisesRegex(ValueError, "speech cache directory"):
            self.cache.fetch("Speech.", lambda _: PCM)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_symlink_entry_is_never_read_or_written_through(self):
        text = "Speech."
        key, _, _ = self.cache.fetch(text, lambda _: PCM)
        entry = self.root / f"{key}.wav"
        unrelated = entry.rename(self.root.parent / "outside.wav")
        original = unrelated.read_bytes()
        entry.symlink_to(unrelated)
        with self.assertRaisesRegex(ValueError, "speech cache miss"):
            self.cache.fetch(text, None)
        replacement = b"\x07\x00"
        self.assertEqual(self.cache.fetch(text, lambda _: replacement), (key, replacement, False))
        self.assertEqual(self.cache.fetch(text, None), (key, replacement, True))
        self.assertEqual(unrelated.read_bytes(), original)

    def test_rejects_symlinks_used_as_cache_root_or_ancestor(self):
        outside = self.root.parent / "outside"
        outside.mkdir()
        self.root.symlink_to(outside, target_is_directory=True)
        for root in (self.root, self.root / "nested"):
            with self.subTest(root=root):
                cache = AudioCache(root, self.profile)
                with self.assertRaisesRegex(ValueError, "speech cache directory"):
                    cache.fetch("Speech.", lambda _: PCM)
                self.assertEqual(list(outside.iterdir()), [])

    def test_directory_at_entry_path_and_its_contents_are_preserved(self):
        text = "Speech."
        key, _, _ = self.cache.fetch(text, lambda _: PCM)
        entry = self.root / f"{key}.wav"
        entry.unlink()
        entry.mkdir()
        unrelated = entry / "keep"
        unrelated.write_text("unrelated")
        with self.assertRaises(Exception) as lookup:
            self.cache.fetch(text, None)
        self.assertIsInstance(lookup.exception, ValueError)
        self.assertIn("speech cache miss", str(lookup.exception))
        with self.assertRaises(OSError):
            self.cache.fetch(text, lambda _: PCM)
        self.assertEqual(list(self.root.iterdir()), [entry])
        self.assertEqual(unrelated.read_text(), "unrelated")

    def test_interrupted_publication_preserves_old_entry_and_allows_retry(self):
        text = "Speech."
        key, _, _ = self.cache.fetch(text, lambda _: PCM)
        path = self.root / f"{key}.wav"
        path.write_bytes(b"invalid older entry")
        with (
            patch.object(os, "replace", side_effect=KeyboardInterrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.cache.fetch(text, lambda _: PCM)
        self.assertEqual(list(self.root.iterdir()), [path])
        self.assertEqual(path.read_bytes(), b"invalid older entry")
        self.assertEqual(self.cache.fetch(text, lambda _: PCM), (key, PCM, False))
        self.assertEqual(self.cache.fetch(text, None), (key, PCM, True))

    def test_concurrent_misses_publish_a_complete_wav(self):
        ready = Barrier(2)

        def synthesize(_):
            ready.wait(timeout=3)
            return PCM

        def fetch():
            return AudioCache(self.root, self.profile).fetch("Speech.", synthesize)

        with ThreadPoolExecutor(max_workers=2) as pool:
            workers = [pool.submit(fetch) for _ in range(2)]
            first, second = [worker.result() for worker in workers]
        self.assertEqual(first[:2], second[:2])
        key, pcm, _ = first
        self.assertEqual(self.cache.fetch("Speech.", None), (key, pcm, True))
        self.assertEqual(list(self.root.iterdir()), [self.root / f"{key}.wav"])


if __name__ == "__main__":
    unittest.main()
