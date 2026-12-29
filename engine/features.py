import os
import re
import struct
import time
import webbrowser
from urllib.parse import quote

import eel
import ollama
import pyautogui

from engine import db, intents, phone
from engine.command import speak
from engine.config import (
    ASSISTANT_NAME,
    BASE_DIR,
    OLLAMA_MODEL,
    OLLAMA_NUM_GPU,
    PICOVOICE_ACCESS_KEY,
)

_chat_history = []
_force_cpu = OLLAMA_NUM_GPU == 0

# Characters allowed in an app name that is not in the database. Anything else
# could be a path or a command.
_SAFE_APP_NAME = re.compile(r"[a-z0-9][a-z0-9 _-]*")


@eel.expose
def playAssistantSound():
    sound = os.path.join(BASE_DIR, "www", "assets", "audio", "start_sound.mp3")
    if not os.path.exists(sound):
        return
    try:
        import pygame
        pygame.mixer.init()
        pygame.mixer.music.load(sound)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():  # Keep script running until audio finishes
            pygame.time.Clock().tick(10)
    except Exception as e:
        print(f"Audio error: {e}")


def openCommand(app_name):
    app_name = app_name.strip().lower()
    if not app_name:
        return

    try:
        path = db.find_app(app_name)
        url = None if path else db.find_url(app_name)

        if path:
            speak(f"Opening {app_name}")
            os.startfile(path)
        elif url:
            speak(f"Opening {app_name}")
            webbrowser.open(url)
        elif app_name == "browser":
            speak("Opening browser")
            webbrowser.open("https://www.google.com")
        elif _SAFE_APP_NAME.fullmatch(app_name):
            # No shell involved: Windows resolves the name or raises OSError.
            os.startfile(app_name)
            speak(f"Opening {app_name}")
        else:
            speak(f"I could not find {app_name}")
    except OSError as e:
        print(f"Open error: {e}")
        speak(f"I could not find {app_name}")


def PlayYoutube(search_term):
    import pywhatkit as kit
    speak(f"Playing {search_term} on youtube")
    kit.playonyt(search_term)


#hotword detection with pvporcupine and pyaudio
def hotword():
    if not PICOVOICE_ACCESS_KEY:
        print("Hotword detection disabled: set PICOVOICE_ACCESS_KEY to enable wake-word listening.")
        return

    import pvporcupine
    import pyaudio

    porcupine = None
    paud = None
    audio_stream = None
    try:
        # pre-trained keywords
        porcupine = pvporcupine.create(access_key=PICOVOICE_ACCESS_KEY, keywords=["jarvis", "alexa"])
        paud = pyaudio.PyAudio()
        audio_stream = paud.open(rate=porcupine.sample_rate, channels=1, format=pyaudio.paInt16, input=True, frames_per_buffer=porcupine.frame_length)

        # loop for streaming
        while True:
            frame = audio_stream.read(porcupine.frame_length, exception_on_overflow=False)
            frame = struct.unpack_from("h" * porcupine.frame_length, frame)

            if porcupine.process(frame) >= 0:
                print("hotword detected")
                pyautogui.keyDown("win")
                pyautogui.press("j")
                time.sleep(2)
                pyautogui.keyUp("win")

    except Exception as e:
        print(f"Hotword detection stopped: {e}")
    finally:
        if audio_stream is not None:
            audio_stream.close()
        if paud is not None:
            paud.terminate()
        if porcupine is not None:
            porcupine.delete()


# find contacts
def findContact(name):
    """Return (+91 number, name), or (None, name) after telling the user."""
    name = name.strip().lower()
    number = db.find_contact_number(name)
    if not number:
        speak(f"{name} does not exist in contacts")
        return None, name
    return intents.format_phone(number), name


def makeCall(name, mobile_no):
    if not phone.is_connected():
        speak("No phone is connected over ADB.")
    elif phone.call(mobile_no):
        speak(f"Calling {name}")
    else:
        speak("I could not start the call.")


def sendMessage(message, mobile_no, name):
    if not phone.is_connected():
        speak("No phone is connected over ADB.")
    elif phone.compose_sms(mobile_no, message):
        speak(f"Your message to {name} is ready on the phone. Press send to deliver it.")
    else:
        speak("I could not open the messaging app.")


def whatsApp(mobile_no, message, flag, name):
    if flag == 'message':
        target_tab = 12
        kaido_message = "I tried to send the message to " + name + ". Please check WhatsApp."
    elif flag == 'call':
        target_tab = 7
        message = ''
        kaido_message = "calling " + name
    else:
        target_tab = 6
        message = ''
        kaido_message = "starting video call with " + name

    whatsapp_url = f"whatsapp://send?phone={mobile_no}&text={quote(message, safe='')}"

    # Opened twice on purpose: the second launch brings the loaded chat into focus.
    os.startfile(whatsapp_url)
    time.sleep(5)
    os.startfile(whatsapp_url)
    time.sleep(1)

    pyautogui.hotkey('ctrl', 'f')
    for _ in range(1, target_tab):
        pyautogui.hotkey('tab')
    pyautogui.hotkey('enter')
    speak(kaido_message)


def _resolve_ollama_model():
    """Return configured Ollama model, or fall back to the first available local model."""
    listed = ollama.list()
    names = [m.model for m in listed.models if m.model]
    if OLLAMA_MODEL in names or not names:
        return OLLAMA_MODEL
    return names[0]


def _ollama_error_message(error, model):
    if isinstance(error, ConnectionError):
        return "Ollama is not running. Start Ollama and try again."
    if isinstance(error, ollama.ResponseError):
        if error.status_code == 404:
            return f"The model {model} is not installed. Run: ollama pull {model}"
        return f"Ollama returned an error: {error.error}"
    return f"The language model request failed: {error}"


def _is_gpu_error(error):
    text = str(error).lower()
    return isinstance(error, ollama.ResponseError) and (
        error.status_code == 500 or "cuda" in text or "memory" in text
    )


def chatBot(query):
    """Send user query to a local Ollama model and speak the response."""
    global _force_cpu
    user_input = str(query).strip()
    if not user_input:
        return ""

    system_msg = {
        "role": "system",
        "content": (
            f"You are {ASSISTANT_NAME}, a helpful, concise desktop voice assistant. "
            "Reply in clear plain text suitable for text-to-speech without markdown. "
            "In this chat you cannot control the computer or any device. If asked to perform "
            "an action, say you did not do it. Never claim that something was done."
        ),
    }
    messages = [system_msg, *_chat_history[-20:], {"role": "user", "content": user_input}]

    model = OLLAMA_MODEL
    try:
        eel.DisplayMessage("Thinking...")
        model = _resolve_ollama_model()

        def ask():
            options = {"num_predict": 400}
            if _force_cpu:
                options["num_gpu"] = 0
            elif OLLAMA_NUM_GPU > 0:
                options["num_gpu"] = OLLAMA_NUM_GPU
            return ollama.chat(model=model, messages=messages, options=options, keep_alive="15m")

        try:
            res = ask()
        except ollama.ResponseError as e:
            if _force_cpu or not _is_gpu_error(e):
                raise
            print(f"Ollama GPU error, retrying on CPU: {e}")
            _force_cpu = True
            res = ask()

        reply = (res.message.content or "").strip()
        _chat_history.append({"role": "user", "content": user_input})
        _chat_history.append({"role": "assistant", "content": reply})
        del _chat_history[:-20]
        print(reply)
        speak(reply)
        return reply
    except Exception as e:
        print(f"Ollama error: {e}")
        error_msg = _ollama_error_message(e, model)
        speak(error_msg)
        return error_msg
