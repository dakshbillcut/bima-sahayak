"""Audio helpers shared by the voice-adaptation scripts (docs/VOICE_ADAPT.md).

`load_audio` decodes any file PyAV reads (m4a, wav) to 16 kHz mono float32,
the same way scripts/voice_draft_transcripts.py does.
"""
from __future__ import annotations

import io
from pathlib import Path

import numpy as np

SR = 16_000


def _decode(container) -> np.ndarray:
    import av

    chunks = []
    resampler = av.AudioResampler(format="flt", layout="mono", rate=SR)
    for frame in container.decode(audio=0):
        for out in resampler.resample(frame):
            chunks.append(out.to_ndarray().reshape(-1))
    for out in resampler.resample(None):
        chunks.append(out.to_ndarray().reshape(-1))
    return np.concatenate(chunks).astype(np.float32) if chunks else np.zeros(0, np.float32)


def load_audio(path: Path | str) -> np.ndarray:
    import av

    with av.open(str(path)) as container:
        return _decode(container)


def load_audio_bytes(data: bytes) -> np.ndarray:
    import av

    with av.open(io.BytesIO(data)) as container:
        return _decode(container)


def write_wav16(path: Path, x: np.ndarray) -> None:
    from scipy.io import wavfile

    path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(str(path), SR, (np.clip(x, -1, 1) * 32767).astype(np.int16))


def read_wav16(path: Path) -> np.ndarray:
    from scipy.io import wavfile

    sr, x = wavfile.read(str(path))
    assert sr == SR, f"{path}: {sr} Hz"
    return x.astype(np.float32) / 32768.0


def aac_roundtrip(x: np.ndarray, bitrate: int = 32_000) -> np.ndarray:
    """Encode to AAC in an MP4 container and decode back: the phone-recording channel."""
    import av

    buf = io.BytesIO()
    with av.open(buf, "w", format="mp4") as out:
        st = out.add_stream("aac", rate=SR)
        st.bit_rate = bitrate
        st.layout = "mono"
        frame = av.AudioFrame.from_ndarray(x.reshape(1, -1).astype(np.float32), format="flt",
                                           layout="mono")
        frame.sample_rate = SR
        for pkt in st.encode(frame):
            out.mux(pkt)
        for pkt in st.encode(None):
            out.mux(pkt)
    # The AAC encoder's priming delay is 1,024 samples (measured: correlation
    # 0.997 at lag 1024, about 0 at lag 0); drop it so the audio stays aligned.
    y = load_audio_bytes(buf.getvalue())[1024:]
    if len(y) >= len(x):
        return y[:len(x)]
    return np.pad(y, (0, len(x) - len(y)))
