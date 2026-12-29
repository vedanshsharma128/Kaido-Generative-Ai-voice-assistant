"""Find which speech model understands your voice best.

    .venv\\Scripts\\python.exe tools\\voice_test.py            record, then compare
    .venv\\Scripts\\python.exe tools\\voice_test.py --replay   compare the same recordings again
    Add --google to also try Google's online recognition (this uploads the recordings to Google).

Recordings stay in the voice_samples folder. Delete it when you are done.
"""
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import speech_recognition as sr

from engine.config import MIC_DEVICE_INDEX, SPEECH_LANG

SAMPLES = os.path.join(ROOT, "voice_samples")
SENTENCES = [
    "set the volume to 100", "set the volume to 200", "set the volume to 50", "set the volume to 15",
    "open notepad", "take a screenshot", "mute the volume", "how much battery do I have left",
    "play believer on youtube", "shut down the system",
]
MODELS = ["base.en", "small.en"]


def record():
    os.makedirs(SAMPLES, exist_ok=True)
    recognizer = sr.Recognizer()
    recognizer.pause_threshold = 1.0
    with sr.Microphone(device_index=MIC_DEVICE_INDEX) as source:
        print("Stay quiet for a moment...")
        recognizer.adjust_for_ambient_noise(source, duration=1.0)
        for number, sentence in enumerate(SENTENCES):
            input(f"\nPress Enter, then say:  {sentence}")
            audio = recognizer.listen(source, timeout=10, phrase_time_limit=8)
            with open(os.path.join(SAMPLES, f"{number}.wav"), "wb") as f:
                f.write(audio.get_wav_data(convert_rate=16000, convert_width=2))


def words(text):
    text = text.lower().replace("one hundred", "100").replace("two hundred", "200")
    text = re.sub(r"\bthe\b", "", text)
    return re.sub(r"[^a-z0-9]", "", text)


def compare(name, transcribe):
    wrong, start = [], time.time()
    for number, sentence in enumerate(SENTENCES):
        path = os.path.join(SAMPLES, f"{number}.wav")
        heard = transcribe(path)
        if words(heard) != words(sentence):
            wrong.append((sentence, heard))
    seconds = (time.time() - start) / len(SENTENCES)
    print(f"\n{name}: {len(SENTENCES) - len(wrong)}/{len(SENTENCES)} correct, {seconds:.1f}s each")
    for sentence, heard in wrong:
        print(f"   you were asked to say {sentence!r}, it heard {heard!r}")


def google(path):
    recognizer = sr.Recognizer()
    with sr.AudioFile(path) as source:
        audio = recognizer.record(source)
    try:
        return recognizer.recognize_google(audio, language=SPEECH_LANG)
    except (sr.UnknownValueError, sr.RequestError) as e:
        return f"(no result {e})"


def main():
    if "--replay" not in sys.argv:
        record()
    from faster_whisper import WhisperModel
    from engine.stt import transcribe_with
    for name in MODELS:
        model = WhisperModel(name, device="cpu", compute_type="int8")
        compare(name, lambda path: transcribe_with(model, path))
    if "--google" in sys.argv:
        compare("google", google)


if __name__ == "__main__":
    main()
