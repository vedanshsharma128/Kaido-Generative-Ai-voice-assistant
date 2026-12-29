import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "kaido.db")
NOTES_PATH = os.path.join(BASE_DIR, "notes.txt")

ASSISTANT_NAME = "kaido"
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:7b")
# -1 lets Ollama decide how many layers go on the GPU; 0 forces CPU.
OLLAMA_NUM_GPU = int(os.getenv("OLLAMA_NUM_GPU", "-1"))
PICOVOICE_ACCESS_KEY = os.getenv("PICOVOICE_ACCESS_KEY", "")
SPEECH_LANG = os.getenv("SPEECH_LANG", "en-IN")
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base.en")
_mic_env = os.getenv("MIC_DEVICE_INDEX", "").strip()
MIC_DEVICE_INDEX = int(_mic_env) if _mic_env.isdigit() else None
# Set KAIDO_ADB=1 to connect an Android phone on startup.
ADB_ENABLED = os.getenv("KAIDO_ADB", "") == "1"
