import os
import re
import struct
import time
import webbrowser
from urllib.parse import quote

import eel
import pyautogui

from engine import agent, db, intents, phone
from engine.command import speak
from engine.config import ASSISTANT_NAME, BASE_DIR, PICOVOICE_ACCESS_KEY

# Characters allowed in an app name that is not in the database. Anything else
# could be a path or a command.
_SAFE_APP_NAME = re.compile(r"[a-z0-9][a-z0-9 _-]*")
# Spoken forms that are not the program's real name.
_ALIASES = {"note pad": "notepad", "calculator": "calc", "file explorer": "explorer"}
# These act as soon as they are started, without asking.
_BLOCKED = {"logoff", "shutdown", "tsdiscon"}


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


def open_app(app_name):
    """Open an app or site. Returns (opened, what happened)."""
    app_name = app_name.strip().lower()
    app_name = _ALIASES.get(app_name, app_name)
    if not app_name:
        return False, "Failed: no app name was given."
    not_found = False, f"I could not find {app_name}."

    try:
        path = db.find_app(app_name)
        url = None if path else db.find_url(app_name)

        if path:
            os.startfile(path)
        elif url:
            webbrowser.open(url)
        elif app_name == "browser":
            webbrowser.open("https://www.google.com")
        elif app_name in _BLOCKED:
            return False, f"I will not open {app_name}, because it can end your session."
        elif _SAFE_APP_NAME.fullmatch(app_name):
            # No shell involved: Windows resolves the name or raises OSError.
            os.startfile(app_name)
        else:
            return not_found
    except OSError as e:
        print(f"Open error: {e}")
        return not_found
    return True, f"Opened {app_name}."


def openCommand(app_name):
    speak(open_app(app_name)[1])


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


def chatBot(query):
    """Hand the request to the agent and speak its reply."""
    reply = agent.run(str(query).strip())
    print(reply)
    speak(reply)
    return reply
