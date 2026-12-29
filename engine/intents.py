"""Turns typed or spoken text into a local command. No side effects.

Patterns are anchored to the whole sentence, so a question that merely mentions
"open" or "volume" still goes to the language model.
"""
import re

_PREFIX = re.compile(
    r"^(?:(?:hey|ok|okay)\s+)?(?:kaido\b[\s,]*)?(?:(?:please|can you|could you|would you)\s+)*"
)
_SUFFIX = re.compile(r"(?:[\s,]+please)?[\s.!?,]*$")

_UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
          "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split()
_WORDS = {word: value for value, word in enumerate(_UNITS)}
for _i, _ten in enumerate(_TENS):
    _WORDS[_ten] = (_i + 2) * 10
    for _unit in range(1, 10):
        _WORDS[f"{_ten} {_UNITS[_unit]}"] = _WORDS[f"{_ten}-{_UNITS[_unit]}"] = (_i + 2) * 10 + _unit
_WORDS.update({"hundred": 100, "one hundred": 100, "full": 100, "max": 100, "maximum": 100})

# Longest first, so "sixty five" is not cut short at "six".
_LEVEL = r"\d{1,3}|" + "|".join(sorted(_WORDS, key=len, reverse=True))
_OWNER = r"(?:(?:the|my) )?"
_SOUND = _OWNER + r"(?:volume|system|sound|audio|speakers?|device|laptop|computer|pc)"
_VOLUME = _OWNER + r"(?:(?:system|device|laptop|computer|pc) )?(?:volume|sound)"
_CHANGE = r"(?:set|put|keep|change|make|reduce|lower|decrease|increase|raise|turn)(?: down| up)?"

_COMPOUND = re.compile(r"(?:\band\b|\bthen\b|,)")

_PATTERNS = [
    ("message", r"send (?:a |an )?(?:whatsapp )?(?:message|sms)(?: to)? (?P<name>.+?)(?: on (?:whatsapp|mobile))?"),
    ("phone_call", r"(?:make (?:a )?)?phone call(?: to)? (?P<name>.+?)(?: on (?:whatsapp|mobile))?"),
    ("video_call", r"(?:make (?:a )?)?video call(?: to)? (?P<name>.+?)(?: on (?:whatsapp|mobile))?"),
    ("youtube", r"play (?P<term>.+?) on youtube"),
    ("open", r"open (?:the |my )?(?P<name>.+)"),
    ("screenshot", r"(?:take|capture) (?:a )?screen ?shot"),
    ("time", r"(?:what time is it|what(?: is|'s) the (?:current )?time|(?:tell me )?(?:the )?current time)(?: now)?"),
    ("note", r"take (?:a )?note"),
    ("shutdown", r"(?:shut ?down|power off|turn off)(?: (?:the|my|this))? (?:system|computer|pc|laptop)"),
    ("unmute", r"unmute(?: " + _SOUND + r")?"),
    ("mute", r"mute(?: " + _SOUND + r")?"),
    ("set_volume", r"(?:" + _CHANGE + r" )?" + _VOLUME + r" (?:to|at) (?P<level>" + _LEVEL + r")\s*(?:%|percent)?"),
    ("volume_up", r"(?:(?:increase|raise|turn up) " + _VOLUME + r"|(?:turn )?" + _VOLUME + r" up)"),
    ("volume_down", r"(?:(?:decrease|reduce|lower|turn down) " + _VOLUME + r"|(?:turn )?" + _VOLUME + r" down)"),
]
_COMPILED = [(name, re.compile(pattern)) for name, pattern in _PATTERNS]


# Battery questions come in too many forms to list, so match on the subject and
# rule out advice questions, other devices and multi-step requests.
_BATTERY = re.compile(r"\b(?:battery|charge (?:left|remaining|do i have)|much charge)\b")
_NOT_BATTERY_STATUS = re.compile(
    r"\b(?:how (?:do|to|can|should|does)|why|replace|improve|save|saving|extend|drain\w*|health|"
    r"buy|car|phone|mobile|and|then|note|remember|search|youtube|open|play)\b"
)


def is_battery_question(cleaned):
    return (len(cleaned.split()) <= 14 and bool(_BATTERY.search(cleaned))
            and not _NOT_BATTERY_STATUS.search(cleaned))


def normalize(text):
    text = " ".join(str(text).lower().split())
    text = _SUFFIX.sub("", text)
    return _PREFIX.sub("", text)


def parse(text):
    """Return (intent, arguments). Intent is "chat" when nothing local matches."""
    cleaned = normalize(text)
    for intent, pattern in _COMPILED:
        match = pattern.fullmatch(cleaned)
        if match and not (intent in ("open", "youtube") and _COMPOUND.search(cleaned)):
            return intent, match.groupdict()
    if is_battery_question(cleaned):
        return "battery", {}
    return "chat", {}


def to_level(value):
    """Volume level from digits or words, capped at 100."""
    return min(_WORDS[value] if value in _WORDS else int(value), 100)


def format_phone(number, country_code="91"):
    """Return the number in +<country><digits> form."""
    number = str(number).strip()
    digits = re.sub(r"\D", "", number)
    if number.startswith("+"):
        return "+" + digits
    if len(digits) == 10 + len(country_code) and digits.startswith(country_code):
        return "+" + digits
    return "+" + country_code + digits.lstrip("0")
