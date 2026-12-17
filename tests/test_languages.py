import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from teacherlang.config import load_config
from teacherlang.hook import handle_event
from teacherlang.input_filter import TutorInput
from teacherlang.languages import (
    LANGUAGES,
    load_languages,
    save_language,
    target_language,
)
from teacherlang.prompts import build_request
from teacherlang.render import Style, render_lesson

SAMPLES = {
    "en": "I has a question.",
    "ru": "Спасибо",
    "ja": "今日は休みです。",
    "ko": "오늘은 쉬어여",
}


class LanguageTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        env = patch.dict(os.environ, TEACHERLANG_HOME=directory.name)
        env.start()
        self.addCleanup(env.stop)

    def test_all_language_pairs(self):
        request = ""

        def capture(message, context, config):
            nonlocal request
            request = build_request(message, context, config.target_language, config.user_language)
            return {"improved": "example", "needs_fix": True}

        for target, language in LANGUAGES.items():
            save_language(self.home, target)
            for source, sample in SAMPLES.items():
                with self.subTest(source=source, target=target):
                    record = handle_event({"prompt": sample}, load_config(), capture)
                    if record is None:
                        self.fail("Expected a lesson")
                    self.assertEqual(record["language"], source)
                    self.assertEqual(record["target_language"], target)
                    mode = "correction" if source == target else "translation"
                    self.assertIn(f"Mode: {mode}", request)
                    self.assertIn(f"Target language: {language.name}", request)
                    self.assertIn(language.pronunciation, request)
                    label = "교정" if source == target else "번역"
                    self.assertIn(label, render_lesson(record, Style(enabled=False)))

    def test_natural_sentences_skipped_only_for_target(self):
        def natural(*_args):
            return {"needs_fix": False}

        for code, sample in SAMPLES.items():
            save_language(self.home, code)
            self.assertIsNone(handle_event({"prompt": sample}, load_config(), natural))
        self.assertIsNotNone(
            handle_event({"prompt": SAMPLES["en"]}, load_config(), natural)
        )

    def test_independent_explanation_language(self):
        save_language(self.home, "ja")
        original = load_config()
        self.assertEqual(original.user_language, "ko")
        for code, language in LANGUAGES.items():
            save_language(self.home, code, "user_language")
            config = load_config()
            self.assertEqual(config.target_language, "ja")
            self.assertEqual(config.user_language, code)
            self.assertIn(
                f"Explanation language: {language.name}",
                build_request(TutorInput(SAMPLES["ko"], "ko"), [], "ja", code),
            )
        self.assertEqual(original.user_language, "ko")
        save_language(self.home, "ru", "user_language")
        save_language(self.home, "en")
        self.assertEqual(load_languages(self.home), ("en", "ru"))
        with patch("teacherlang.settings_file.os.replace", side_effect=OSError):
            with self.assertRaises(OSError):
                save_language(self.home, "ja", "user_language")
        self.assertEqual(load_languages(self.home), ("en", "ru"))

    def test_invalid_user_language_keeps_target(self):
        path = self.home / "language.json"
        for value in ([], "unknown", None):
            data = {"target_language": "ja", "user_language": value}
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(load_languages(self.home), ("ja", "ko"))

    def test_defaults_and_failed_save(self):
        self.assertEqual(load_languages(self.home).target_language, "en")
        path = self.home / "language.json"
        for text in (
            "{",
            json.dumps({"target_language": []}),
            '{"target_language":"xx"}',
        ):
            path.write_text(text, encoding="utf-8")
            self.assertEqual(load_languages(self.home).target_language, "en")
        save_language(self.home, "ja")
        with (
            patch("teacherlang.settings_file.os.replace", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            save_language(self.home, "ru")
        self.assertEqual(load_languages(self.home).target_language, "ja")
        self.assertEqual(target_language({"language": "ko"}), "en")
