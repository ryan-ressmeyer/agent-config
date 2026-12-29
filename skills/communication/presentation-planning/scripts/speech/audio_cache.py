# /// script
# requires-python = ">=3.11"
# ///
"""Persist Kokoro speech events as content-addressed WAVs."""

import errno
import json
import os
import stat
import struct
import wave
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from uuid import uuid4

if __package__:
    from .passages import SAMPLE_RATE, SAMPLE_WIDTH
else:
    from passages import SAMPLE_RATE, SAMPLE_WIDTH


def _valid_pcm(pcm: bytes) -> bool:
    return isinstance(pcm, bytes) and bool(pcm) and len(pcm) % SAMPLE_WIDTH == 0


def _encode_wav(key: str, pcm: bytes) -> bytes:
    buffer = BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setparams((1, SAMPLE_WIDTH, SAMPLE_RATE, 0, "NONE", "not compressed"))
        audio.writeframes(pcm)
    wav = buffer.getvalue()
    # Keep the key-bound checksum in the WAV, so one atomic write publishes the whole entry.
    digest = sha256(bytes.fromhex(key) + pcm).digest()
    chunk = b"scid" + struct.pack("<I", len(digest)) + digest
    return wav[:4] + struct.pack("<I", len(wav) + len(chunk) - 8) + wav[8:] + chunk


def _decode_wav(key: str, contents: bytes) -> bytes | None:
    try:
        with wave.open(BytesIO(contents), "rb") as audio:
            pcm = audio.readframes(audio.getnframes())
    except (EOFError, struct.error, wave.Error):
        return None
    if _valid_pcm(pcm) and _encode_wav(key, pcm) == contents:
        return pcm
    return None


@contextmanager
def _open_directory(path: Path, *, create: bool = False) -> Iterator[int]:
    # Traverse without following symlinks, and anchor later operations to the open directory.
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(path.anchor, flags)
    try:
        for part in path.parts[1:]:
            try:
                child = os.open(part, flags, dir_fd=descriptor)
            except FileNotFoundError:
                if not create:
                    raise
                with suppress(FileExistsError):
                    os.mkdir(part, 0o700, dir_fd=descriptor)
                child = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        if os.fstat(descriptor).st_mode & 0o022:
            raise ValueError(f"speech cache directory is writable by other users: {path}")
        yield descriptor
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            raise ValueError(f"invalid speech cache directory: {path}") from exc
        raise
    finally:
        os.close(descriptor)


def _read_entry(directory: int, name: str, key: str) -> bytes | None:
    try:
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOENT):
            return None
        raise
    try:
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return None
        with os.fdopen(descriptor, "rb", closefd=False) as file:
            return _decode_wav(key, file.read())
    finally:
        os.close(descriptor)


def _publish(directory: int, name: str, data: bytes) -> None:
    temp = f".{uuid4().hex}.tmp"
    descriptor = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=directory)
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, name, src_dir_fd=directory, dst_dir_fd=directory)
    finally:
        with suppress(FileNotFoundError):
            os.unlink(temp, dir_fd=directory)


class AudioCache:
    """Cache exact expanded speech for a fixed, JSON-serializable synthesis profile."""

    def __init__(self, root: Path, profile: dict):
        self._root = Path(os.path.abspath(root))
        self._profile = json.dumps(
            [1, "mono PCM16LE", SAMPLE_RATE, profile],
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("ascii")

    def fetch(
        self, text: str, synthesize: Callable[[str], bytes] | None
    ) -> tuple[str, bytes, bool]:
        """Return the key, raw PCM and hit status. With no synthesizer, require a hit."""
        key = sha256(self._profile + b"\n" + text.encode("utf-8")).hexdigest()
        name = f"{key}.wav"
        with suppress(FileNotFoundError), _open_directory(self._root) as directory:
            if (pcm := _read_entry(directory, name, key)) is not None:
                return key, pcm, True
        if synthesize is None:
            raise ValueError(f"speech cache miss for {key}")
        pcm = synthesize(text)
        if not _valid_pcm(pcm):
            raise ValueError("synthesis must return nonempty 16-bit PCM frames")
        with _open_directory(self._root, create=True) as directory:
            _publish(directory, name, _encode_wav(key, pcm))
        return key, pcm, False
