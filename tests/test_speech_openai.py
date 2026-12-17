import io
import json
import unittest
import wave
from unittest.mock import patch

from teacherlang.speech_openai import SpeechError, synthesize

try:
    from websockets.datastructures import Headers
    from websockets.exceptions import InvalidStatus
    from websockets.http11 import Response
except ImportError:
    InvalidStatus = None

API_KEY = "test-key"
CHUNK = {"type": "response.output_audio.delta", "delta": "AQI="}
DONE = {"type": "response.done", "response": {"status": "completed"}}


class SpeechKeyTest(unittest.TestCase):
    def test_missing_key_fails_without_request(self):
        with self.assertRaisesRegex(SpeechError, "API 키"):
            synthesize("Hi.", "", "marin")


@unittest.skipIf(InvalidStatus is None, "requires websockets 16")
class SynthesizeTest(unittest.TestCase):
    def setUp(self):
        connector = patch("teacherlang.speech_openai.connect")
        self.connect = connector.start()
        self.addCleanup(connector.stop)
        self.socket = self.connect.return_value.__enter__.return_value

    def test_request_and_wav(self):
        self.socket.recv.side_effect = map(
            json.dumps,
            [
                {"type": "session.created"},
                CHUNK,
                CHUNK,
                DONE,
            ],
        )
        audio = synthesize("こんにちは", API_KEY, "cedar", timeout=5, language="ja")
        self.connect.assert_called_once_with(
            "wss://api.openai.com/v1/realtime?model=gpt-realtime-2.1-mini",
            additional_headers={"Authorization": f"Bearer {API_KEY}"},
            open_timeout=5,
            close_timeout=1,
        )
        event = json.loads(self.socket.send.call_args.args[0])
        self.assertEqual(event["type"], "response.create")
        response = event["response"]
        self.assertIn("Japanese", response["instructions"])
        self.assertEqual(response["input"][0]["content"][0]["text"], "こんにちは")
        self.assertEqual(response["audio"]["output"]["voice"], "cedar")
        with wave.open(io.BytesIO(audio)) as wav:
            self.assertEqual(wav.getframerate(), 24000)
            self.assertEqual(wav.getnchannels(), 1)
            self.assertEqual(wav.getsampwidth(), 2)
            self.assertEqual(wav.readframes(2), b"\x01\x02" * 2)

    def test_empty_invalid_and_partial_audio_are_not_returned(self):
        for events in (
            [DONE],
            [{**CHUNK, "delta": "!"}],
            [CHUNK, {**DONE, "response": {"status": "incomplete"}}],
            [
                {
                    "type": "error",
                    "error": {"code": "invalid_api_key", "message": API_KEY},
                }
            ],
        ):
            self.socket.recv.side_effect = map(json.dumps, events)
            with self.subTest(events=events), self.assertRaises(SpeechError) as caught:
                synthesize("Hi.", API_KEY, "marin")
            self.assertNotIn(API_KEY, str(caught.exception))

    def test_http_errors_never_leak_the_key_or_body(self):
        if InvalidStatus is None:
            self.skipTest("requires websockets 16")
        for status, expected in (
            (401, "올바르지 않습니다"),
            (429, "한도"),
            (500, "HTTP 500"),
        ):
            self.connect.side_effect = InvalidStatus(
                Response(status, API_KEY, Headers())
            )
            with (
                self.subTest(status=status),
                self.assertRaisesRegex(SpeechError, expected) as caught,
            ):
                synthesize("Hi.", API_KEY, "marin")
            self.assertNotIn(API_KEY, str(caught.exception))
            self.assertIsNone(caught.exception.__cause__)

    def test_network_failures(self):
        for error in (OSError("down"), TimeoutError("timed out")):
            self.socket.recv.side_effect = error
            with (
                self.subTest(error=error),
                self.assertRaisesRegex(SpeechError, "연결하지 못했습니다"),
            ):
                synthesize("Hi.", API_KEY, "marin")
