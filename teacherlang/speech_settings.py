"""Speech playback preferences, including the OpenAI API key, stored next to the lesson log."""

from dataclasses import asdict, dataclass, field
from pathlib import Path

from .languages import LANGUAGES
from .settings_file import read_json_object, write_json_atomic

MACOS = "macos"
OPENAI = "openai"
PROVIDERS = {MACOS: "macOS 내장", OPENAI: "OpenAI"}
SPEEDS = (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)

# Built-in Realtime voices.
VOICES = ("alloy", "ash", "ballad", "coral", "echo", "sage",
          "shimmer", "verse", "marin", "cedar")
DEFAULT_VOICE = "marin"


@dataclass(frozen=True)
class SpeechSettings:
    api_key: str = ""
    voice: str = DEFAULT_VOICE
    auto_play: bool = False
    provider: str = MACOS
    speed: float = 1.0
    local_voices: dict[str, str] = field(default_factory=dict)


def load_speech_settings(path: Path) -> SpeechSettings:
    """Returns saved settings; a missing or malformed value falls back to its default."""
    data = read_json_object(path)
    defaults = SpeechSettings()
    api_key = data.get("api_key")
    voice = data.get("voice")
    auto_play = data.get("auto_play")
    speed = data.get("speed")
    local = data.get("local_voices")
    if not isinstance(local, dict):
        local = {}
    return SpeechSettings(
        provider=OPENAI if data.get("provider") == OPENAI else MACOS,
        speed=next((value for value in SPEEDS if value == speed), defaults.speed),
        local_voices={code: name for code, name in local.items()
                      if code in LANGUAGES and isinstance(name, str)},
        api_key=api_key.strip() if isinstance(api_key, str) else defaults.api_key,
        voice=voice if voice in VOICES else defaults.voice,
        auto_play=auto_play if isinstance(auto_play, bool) else defaults.auto_play,
    )


def save_speech_settings(path: Path, settings: SpeechSettings) -> None:
    """The file holds the API key; write_json_atomic replaces it with a 0600 file."""
    write_json_atomic(path, asdict(settings))
