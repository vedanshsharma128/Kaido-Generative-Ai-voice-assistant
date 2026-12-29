from pycaw.pycaw import AudioUtilities


def _endpoint():
    return AudioUtilities.GetSpeakers().EndpointVolume


def get_volume() -> int:
    return round(_endpoint().GetMasterVolumeLevelScalar() * 100)


def set_volume(level: int):
    """
    Set system volume. Level should be between 0 and 100.
    """
    # Clamp level between 0 and 100
    level = max(0, min(100, level))
    _endpoint().SetMasterVolumeLevelScalar(level / 100.0, None)


def mute_volume():
    _endpoint().SetMute(1, None)


def unmute_volume():
    _endpoint().SetMute(0, None)
