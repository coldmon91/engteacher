import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from teacherlang.speech_macos import start_speech, voices
from teacherlang.speech_settings import (
    SpeechSettings,
    load_speech_settings,
    save_speech_settings,
)

VOICE_LIST = """Albert       en_US    # Hello
Samantha (US)     en_US    # Hello
Samantha (US)     en_US    # Hello
Kyoko      ja_JP    # Hello
"""


class NativeSpeechTest(unittest.TestCase):
    @patch("teacherlang.speech_macos._voice_list", return_value=VOICE_LIST)
    def test_voices(self, _listing):
        self.assertEqual(voices("en"), ("Samantha (US)", "Albert"))
        self.assertEqual(voices("ja"), ("Kyoko",))
        self.assertEqual(voices("ko"), ("Yuna",))
        self.assertEqual(voices("ru"), ("Milena",))

    @patch("teacherlang.speech_macos._voice_list", return_value=VOICE_LIST)
    def test_local_voice_rate_and_input(self, _listing):
        settings = SpeechSettings(
            speed=0.5, local_voices={"en": "Albert", "ja": "missing"}
        )
        with patch("teacherlang.speech_macos.subprocess.Popen") as launch:
            inputs = []
            launch.side_effect = lambda args, **kw: inputs.append(kw["stdin"].read())
            start_speech("-hello", settings, "en")
            args = launch.call_args.args[0]
            self.assertEqual(inputs, [b"-hello"])
            self.assertEqual(
                args, ["/usr/bin/say", "-v", "Albert", "-r", "88", "-f", "-"]
            )
            start_speech("こんにちは", settings, "ja")
            args = launch.call_args.args[0]
            self.assertIn("Kyoko", args)

    def test_settings_migration_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "speech.json"
            path.write_text(
                '{"api_key":"existing","voice":"cedar","auto_play":true}',
                encoding="utf-8",
            )
            self.assertEqual(
                load_speech_settings(path),
                SpeechSettings(
                    api_key="existing", voice="cedar", auto_play=True, provider="macos"
                ),
            )
            settings = SpeechSettings(
                provider="openai", speed=0.75, local_voices={"en": "Albert"}
            )
            save_speech_settings(path, settings)
            self.assertEqual(load_speech_settings(path), settings)
