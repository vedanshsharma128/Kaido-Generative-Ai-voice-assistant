import ctypes
import io
import os
import subprocess
from datetime import datetime

import eel
import pyttsx3
import speech_recognition as sr

from engine import intents, tools
from engine.config import MIC_DEVICE_INDEX, NOTES_PATH, SPEECH_LANG, WHISPER_MODEL

_whisper_model = None


def _get_whisper_model():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel
        _whisper_model = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    return _whisper_model


#used to speak and display message
def speak(text):
    text = str(text)
    eel.DisplayMessage(text)
    eel.receiverText(text)
    try:
        engine = pyttsx3.init('sapi5')
        voices = engine.getProperty('voices')
        if voices:
            engine.setProperty('voice', voices[0].id)
        engine.setProperty('rate', 174)
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        print(f"TTS error: {e}")


#used to take command from user
#it uses speech recognition to take command from user and return the command in string format
def takecommand():
    r = sr.Recognizer()
    r.pause_threshold = 1.0
    r.phrase_threshold = 0.3
    r.non_speaking_duration = 0.5
    r.dynamic_energy_threshold = True

    try:
        with sr.Microphone(device_index=MIC_DEVICE_INDEX) as source:
            print('listening....')
            eel.DisplayMessage('listening....')
            r.adjust_for_ambient_noise(source, duration=0.8)
            audio = r.listen(source, timeout=8, phrase_time_limit=12)

        print('recognizing')
        eel.DisplayMessage('recognizing....')
        try:
            model = _get_whisper_model()
            wav_bytes = audio.get_wav_data(convert_rate=16000, convert_width=2)
            segments, _ = model.transcribe(
                io.BytesIO(wav_bytes),
                beam_size=5,
                language="en",
                vad_filter=True,
            )
            query = " ".join(seg.text.strip() for seg in segments).strip()
        except Exception as whisper_err:
            print(f"Local Whisper fallback to Google STT: {whisper_err}")
            query = r.recognize_google(audio, language=SPEECH_LANG)

        if not query:
            eel.DisplayMessage("Could not understand audio.")
            return ""

        print(f"user said: {query}")
        eel.DisplayMessage(query)
        return query

    except sr.WaitTimeoutError:
        print("Listening timed out (no speech detected).")
        eel.DisplayMessage("No speech detected.")
        return ""
    except sr.UnknownValueError:
        print("Could not understand audio.")
        eel.DisplayMessage("Could not understand audio.")
        return ""
    except sr.RequestError as e:
        print(f"Speech recognition service error: {e}")
        eel.DisplayMessage("Speech recognition unavailable.")
        return ""
    except Exception as e:
        print(f"Voice input error: {e}")
        eel.DisplayMessage("Microphone error.")
        return ""


def confirm(question):
    """Native Yes/No dialog, No by default. A web page or misheard word cannot answer it."""
    # MB_YESNO | MB_ICONWARNING | MB_DEFBUTTON2 | MB_SETFOREGROUND | MB_TOPMOST
    flags = 0x4 | 0x30 | 0x100 | 0x10000 | 0x40000
    return ctypes.windll.user32.MessageBoxW(None, question, "Kaido", flags) == 6  # IDYES


@eel.expose
def allCommands(message=1):
    try:
        if message == 1:
            query = takecommand()
        else:
            query = str(message).strip()
        if not query:
            return
        eel.senderText(query)
        run_command(query)
    except Exception as e:
        print(f"Command error: {e}")
        speak("Sorry, something went wrong with that command.")
    finally:
        eel.ShowHood()


def run_command(query):
    intent, args = intents.parse(query)

    if intent in ("message", "phone_call", "video_call"):
        contact_command(intent, args["name"])
    elif intent == "open":
        from engine.features import openCommand
        openCommand(args["name"])
    elif intent == "youtube":
        from engine.features import PlayYoutube
        PlayYoutube(args["term"])
    elif intent == "screenshot":
        from engine.screenshot import take_screenshot
        take_screenshot()
        speak("Screenshot taken")
    elif intent == "time":
        speak(f"The current time is {datetime.now().strftime('%I:%M %p')}")
    elif intent == "battery":
        speak(tools.battery())
    elif intent == "note":
        take_note()
    elif intent == "shutdown":
        shut_down()
    elif intent in ("mute", "unmute", "set_volume", "volume_up", "volume_down"):
        volume_command(intent, args)
    else:
        from engine.features import chatBot
        chatBot(query)


def contact_command(intent, spoken_name):
    from engine.features import findContact, makeCall, sendMessage, whatsApp

    contact_no, name = findContact(spoken_name)
    if not contact_no:
        return

    speak("Which mode you want to use whatsapp or mobile")
    preference = takecommand().lower()
    use_whatsapp = "whatsapp" in preference or "what's app" in preference
    if not use_whatsapp and "mobile" not in preference:
        speak("Cancelled. Please say whatsapp or mobile next time.")
        return
    if intent == "video_call" and not use_whatsapp:
        speak("Video calls are only available on whatsapp.")
        return

    text = ""
    if intent == "message":
        speak("what message to send")
        text = takecommand()
        if not text:
            speak("I did not hear a message, so nothing was sent.")
            return

    if use_whatsapp:
        flag = {"message": "message", "phone_call": "call", "video_call": "video call"}[intent]
        whatsApp(contact_no, text, flag, name)
    elif intent == "message":
        sendMessage(text, contact_no, name)
    else:
        makeCall(name, contact_no)


def take_note():
    speak("What should I write?")
    note = takecommand()
    if not note:
        speak("No note saved.")
        return
    with open(NOTES_PATH, "a", encoding="utf-8") as f:
        f.write(f"{note}\n")
    speak("Note saved.")


def shut_down():
    if not confirm("Shut down this computer now?"):
        speak("Shutdown cancelled.")
        return
    speak("Shutting down the system")
    subprocess.run(["shutdown", "/s", "/t", "5"])


def volume_command(intent, args):
    from engine import volume_control

    if intent == "mute":
        volume_control.mute_volume()
        speak("Volume muted")
    elif intent == "unmute":
        volume_control.unmute_volume()
        speak("Volume unmuted")
    else:
        if intent == "set_volume":
            level = intents.to_level(args["level"])
        else:
            step = 10 if intent == "volume_up" else -10
            level = max(0, min(100, volume_control.get_volume() + step))
        volume_control.set_volume(level)
        speak(f"Volume set to {level} percent")
