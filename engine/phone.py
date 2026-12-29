"""Android calls and SMS over ADB."""
import shlex
import shutil
import subprocess


def is_connected():
    if not shutil.which("adb"):
        return False
    try:
        result = subprocess.run(["adb", "get-state"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.stdout.strip() == "device"


def _am_start(*args):
    # `adb shell` hands its arguments to the phone's shell, so each one is quoted.
    command = ["adb", "shell", "am", "start", *(shlex.quote(a) for a in args)]
    try:
        return subprocess.run(command, capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def call(number):
    return _am_start("-a", "android.intent.action.CALL", "-d", f"tel:{number}")


def compose_sms(number, message):
    """Open the SMS app with the message filled in; the user presses send."""
    return _am_start(
        "-a", "android.intent.action.SENDTO", "-d", f"smsto:{number}", "--es", "sms_body", message
    )
