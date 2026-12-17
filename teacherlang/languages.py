"""Learning languages shared by the hook, viewers and speech playback."""

from pathlib import Path
from typing import NamedTuple

from .settings_file import read_json_object, write_json_atomic


class Language(NamedTuple):
    label: str
    name: str
    pronunciation: str


LANGUAGES = {
    "en": Language("영어", "English", "American English IPA in slashes"),
    "ru": Language("러시아어", "Russian", "Cyrillic with stress marks"),
    "ja": Language("일본어", "Japanese", "hiragana readings"),
    "ko": Language("한국어", "Korean", "standard Hangul pronunciation in brackets"),
}
DEFAULT_LANGUAGE = "en"
DEFAULT_USER_LANGUAGE = "ko"


class LanguageSettings(NamedTuple):
    target_language: str
    user_language: str


def target_language(record: dict) -> str:
    code = record.get("target_language")
    return code if isinstance(code, str) and code in LANGUAGES else DEFAULT_LANGUAGE


def load_languages(home: Path) -> LanguageSettings:
    data = read_json_object(home / "language.json")
    user = data.get("user_language")
    if not isinstance(user, str) or user not in LANGUAGES:
        user = DEFAULT_USER_LANGUAGE
    return LanguageSettings(target_language(data), user)


def save_language(home: Path, code: str, field: str = "target_language") -> None:
    if field not in LanguageSettings._fields or code not in LANGUAGES:
        raise ValueError((field, code))
    path = home / "language.json"
    data = read_json_object(path)
    data[field] = code
    write_json_atomic(path, data)
