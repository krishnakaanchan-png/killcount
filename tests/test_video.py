import os
import unittest
import xml.etree.ElementTree as ElementTree
from unittest.mock import patch

from video.azure_tts import _creds, build_ssml
from video.hackathon import validate_plan
from video.hackathon_narration import SEGMENTS


class VideoTests(unittest.TestCase):
    def test_submission_plan_leaves_time_below_limit(self):
        validate_plan(SEGMENTS)
        self.assertLessEqual(sum(segment["seconds"] for segment in SEGMENTS), 115)

    def test_long_plan_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_plan([{**SEGMENTS[0], "seconds": 121}])

    def test_narration_discloses_curated_evidence(self):
        transcript = " ".join(segment["text"] for segment in SEGMENTS)
        self.assertIn("not customer outcomes", transcript)
        self.assertIn("Azure OpenAI", transcript)

    def test_ssml_quotes_attributes_and_escapes_text(self):
        text = build_ssml("Two < three & four.", 'voice"name', style='style"name')
        document = ElementTree.fromstring(text)
        self.assertIn("Two < three & four.", "".join(document.itertext()))

    def test_region_cannot_redirect_speech_credentials(self):
        with patch.dict(os.environ, {"AZURE_SPEECH_KEY": "not-a-real-key", "AZURE_SPEECH_REGION": "evil.example/path"}):
            with self.assertRaises(ValueError):
                _creds()