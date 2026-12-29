# /// script
# requires-python = ">=3.11"
# ///
"""US English Kokoro adapter. Load the optional ML stack only for synthesis."""

import re

REPO = "hexgrad/Kokoro-82M"
REVISION = "f3ff3571791e39611d31c381e3a41a3af07b4987"


def phoneme_chunks(pipeline, text):
    """Inspect the English frontend before Kokoro can drop or truncate input."""
    # Misaki can lose a comparison, speak a fraction as two integers, or omit a sign.
    if re.search(r"[$<>−²³]|\d\s*/\s*\d", text):
        raise ValueError("Spell out currency, comparisons, signs and fractions in the dictionary")
    _, tokens = pipeline.g2p(text)
    for token in tokens:
        if not token.phonemes and any(c.isalnum() for c in token.text):
            raise ValueError(f"Missing pronunciation for {token.text!r}")
    chunks = list(pipeline.en_tokenize(tokens))
    original = "".join(c for c in text if c.isalnum())
    submitted = "".join(c for gs, _, _ in chunks for c in gs if c.isalnum())
    if not original or submitted != original:
        raise ValueError("Kokoro tokenization changed the words or numbers. Check the expansion.")
    for _, ps, _ in chunks:
        if not ps or len(ps) > 510:
            raise ValueError(f"Invalid Kokoro chunk of {len(ps)} phonemes. Check the expansion.")
        unknown = set(ps).difference(pipeline.model.vocab)
        if unknown:
            raise ValueError(f"Unsupported phonemes {sorted(unknown)}. Check the expansion.")
        yield ps


def pcm16(audio):
    import numpy as np

    samples = audio.numpy()
    if samples.ndim != 1 or not samples.size or not np.isfinite(samples).all():
        raise ValueError("Missing or non-finite audio from Kokoro")
    peak = float(np.max(np.abs(samples)))
    if peak < 1 / 32767:
        raise ValueError("Silent audio from Kokoro")
    return np.rint(samples * (32767 / max(1.0, peak))).astype("<i2").tobytes()


def speak(pipeline, pack, speed, text, encode=pcm16):
    pcm = bytearray()
    for ps in phoneme_chunks(pipeline, text):
        # The raw phoneme interface returns one result or fails on overlong input.
        results = list(pipeline.generate_from_tokens(ps, voice=pack, speed=speed))
        if len(results) != 1 or results[0].audio is None:
            raise ValueError("Missing Kokoro audio for a chunk")
        pcm.extend(encode(results[0].audio))
    return bytes(pcm)


class Kokoro:
    def __init__(self, voices, device, speed):
        import torch
        from huggingface_hub import hf_hub_download
        from kokoro import KModel, KPipeline

        def cached(name):
            return hf_hub_download(REPO, name, revision=REVISION)

        self.device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.speed = speed
        if self.device == "cuda" and not torch.cuda.is_available():
            raise ValueError("CUDA unavailable. Use --device cpu.")
        model = KModel(repo_id=REPO, config=cached("config.json"), model=cached("kokoro-v1_0.pth"))
        self.pipeline = KPipeline(lang_code="a", repo_id=REPO, model=model.to(self.device).eval())
        # KPipeline.load_voice recognizes a CPU FloatTensor and moves it to the model itself.
        self.packs = {v: self.pipeline.load_voice(cached(f"voices/{v}.pt")) for v in voices}

    def __call__(self, voice, text):
        return speak(self.pipeline, self.packs[voice], self.speed, text)

    def peak_mib(self):
        import torch

        return torch.cuda.max_memory_allocated() / 2**20 if self.device == "cuda" else None
