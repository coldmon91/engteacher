"""Select installed voices and play lesson text locally with macOS say."""

import re
import subprocess
import tempfile
from functools import lru_cache

from .speech_settings import SpeechSettings

SAY = "/usr/bin/say"
PREFERRED = {"en": "Samantha", "ja": "Kyoko", "ko": "Yuna", "ru": "Milena"}
LOCALES = {"en": "en_US", "ja": "ja_JP", "ko": "ko_KR", "ru": "ru_RU"}
BASE_WPM = 175


@lru_cache(maxsize=1)
def _voice_list() -> str:
    try:
        return subprocess.run(
            [SAY, "-v", "?"],
            capture_output=True,
            check=True,
            encoding="utf-8",
            timeout=3,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def voices(language: str) -> tuple[str, ...]:
    locale = LOCALES[language]
    names = re.findall(rf"^(.+?)[ \t]+{locale}[ \t]+#", _voice_list(), re.MULTILINE)
    preferred = PREFERRED[language]
    unique = list(dict.fromkeys(names))
    unique.sort(key=lambda name: name.split(" (")[0] != preferred)
    return tuple(unique) or (preferred,)


def start_speech(
    text: str, settings: SpeechSettings, language: str
) -> subprocess.Popen:
    available = voices(language)
    selected = settings.local_voices.get(language)
    voice = selected if selected in available else available[0]
    rate = round(BASE_WPM * settings.speed)
    # Keep lesson text out of process arguments and avoid blocking on a full pipe.
    with tempfile.TemporaryFile() as source:
        source.write(text.replace("[[", "[ [").encode("utf-8"))
        source.seek(0)
        return subprocess.Popen(
            [SAY, "-v", voice, "-r", str(rate), "-f", "-"],
            stdin=source,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
