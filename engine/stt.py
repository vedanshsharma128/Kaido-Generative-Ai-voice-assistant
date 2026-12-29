"""Speech to text with a local Whisper model."""
import io
import threading

from engine.config import WHISPER_MODEL

# Words Kaido expects to hear. No numbers here: they would bias what is heard.
HINT = "Kaido, open Notepad. Set the volume. Mute. Take a screenshot. How much battery is left? Play on YouTube."

_model = None
_lock = threading.Lock()


def load_model():
    global _model
    with _lock:
        if _model is None:
            from faster_whisper import WhisperModel
            _model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    return _model


def transcribe_with(model, audio):
    """audio is a file path or file-like object."""
    segments, _ = model.transcribe(
        audio,
        beam_size=5,
        language="en",
        vad_filter=True,
        initial_prompt=HINT,
        condition_on_previous_text=False,
    )
    return " ".join(seg.text.strip() for seg in segments).strip()


def transcribe(wav_bytes):
    return transcribe_with(load_model(), io.BytesIO(wav_bytes))
