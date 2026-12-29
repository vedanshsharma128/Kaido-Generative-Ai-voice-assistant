"""Actions the agent may take. Each returns a short, truthful result for the model.

Messaging and calls are deliberately not here yet.
"""
import os
import subprocess
from datetime import datetime

from engine.config import NOTES_PATH

_TOOLS = {}


def tool(description, **params):
    """Register a function. Each keyword is param=(json_type, description)."""
    def register(func):
        _TOOLS[func.__name__] = (func, {
            "type": "function",
            "function": {
                "name": func.__name__,
                "description": description,
                "parameters": {
                    "type": "object",
                    "properties": {k: {"type": t, "description": d} for k, (t, d) in params.items()},
                    "required": list(params),
                },
            },
        })
        return func
    return register


def schemas():
    return [schema for _, schema in _TOOLS.values()]


def run(name, arguments):
    if name not in _TOOLS:
        return f"Failed: there is no tool called {name}."
    try:
        return _TOOLS[name][0](**(arguments or {}))
    except Exception as e:
        print(f"Tool {name} failed: {e}")
        return f"Failed: {e}"


@tool("Open an app or website on this computer.", name=("string", "App or site, e.g. notepad, youtube"))
def open_app(name):
    from engine.features import open_app as launch
    return launch(str(name))[1]


@tool("Set the speaker volume to an exact level.", level=("integer", "0 to 100"))
def set_volume(level):
    from engine import volume_control
    level = max(0, min(100, int(level)))
    volume_control.set_volume(level)
    return f"Volume is now {level} percent."


@tool("Mute or unmute the speakers.", muted=("boolean", "true to mute, false to unmute"))
def set_mute(muted):
    from engine import volume_control
    if str(muted).lower() in ("false", "0", "no"):
        volume_control.unmute_volume()
        return "Sound is unmuted."
    volume_control.mute_volume()
    return "Sound is muted."


@tool("Take a screenshot of the screen and save it.")
def take_screenshot():
    from engine.screenshot import take_screenshot as capture
    return f"Screenshot saved to {capture()}"


@tool("Get the current date and time on this computer.")
def get_datetime():
    return datetime.now().strftime("%A %d %B %Y, %I:%M %p")


@tool("Get the battery level of this laptop and whether it is charging.")
def battery():
    import psutil
    status = psutil.sensors_battery()
    if not status:
        return "I could not read a battery on this computer."
    charging = " and charging" if status.power_plugged else ""
    return f"Battery is at {status.percent:.0f} percent{charging}."


@tool("Get CPU, memory, disk and battery usage of this computer.")
def system_status():
    import psutil
    disk = psutil.disk_usage(os.path.abspath(os.sep))
    status = (f"CPU {psutil.cpu_percent(interval=0.5):.0f} percent, "
              f"memory {psutil.virtual_memory().percent:.0f} percent, "
              f"disk {disk.percent:.0f} percent used")
    battery = psutil.sensors_battery()
    if battery:
        status += f", battery {battery.percent:.0f} percent"
    return status + "."


@tool("Save a note for the user.", text=("string", "The note"))
def save_note(text):
    text = " ".join(str(text).split())
    if not text:
        return "Failed: the note was empty."
    with open(NOTES_PATH, "a", encoding="utf-8") as f:
        f.write(text + "\n")
    return "Note saved."


@tool("Read saved notes. Use for anything the user asked you to remember or note down.")
def read_notes():
    if not os.path.exists(NOTES_PATH):
        return "There are no notes."
    with open(NOTES_PATH, encoding="utf-8", errors="replace") as f:
        lines = [line.strip() for line in f if line.strip()]
    return "\n".join(lines[-10:]) or "There are no notes."


@tool("Play a video or song on YouTube.", query=("string", "What to play"))
def play_youtube(query):
    import pywhatkit
    pywhatkit.playonyt(str(query))
    return f"Opened YouTube for {query}."


@tool("Shut down this computer. The user is asked to confirm first.")
def shutdown_computer():
    from engine.command import confirm
    if not confirm("Shut down this computer now?"):
        return "The user said no. The computer was not shut down."
    subprocess.run(["shutdown", "/s", "/t", "5"], check=True)
    return "The computer is shutting down."
