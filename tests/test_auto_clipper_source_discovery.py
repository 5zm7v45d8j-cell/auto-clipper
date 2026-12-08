import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import auto_clipper


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


class SourceDiscoveryTests(unittest.TestCase):
    def test_search_filters_for_creative_commons_and_marks_review_required(self):
        payload = {"items": [{
            "id": {"videoId": "video123"},
            "snippet": {
                "title": "GTA 6 gameplay",
                "channelTitle": "Creator",
                "channelId": "channel123",
                "publishedAt": "2026-12-01T10:00:00Z",
            },
        }]}
        with patch("auto_clipper.urllib.request.urlopen", return_value=FakeResponse(payload)) as mocked:
            found = auto_clipper.discover_reusable_youtube_sources(
                auto_clipper.APIConfig(youtube_api_key="test-key"), ["GTA 6"], 5
            )
        request = mocked.call_args.args[0]
        params = parse_qs(urlparse(request.full_url).query)
        self.assertEqual(params["videoLicense"], ["creativeCommon"])
        self.assertEqual(params["maxResults"], ["5"])
        self.assertEqual(found[0]["rights_status"], "review_required")
        self.assertFalse(found[0]["download_allowed"])
        self.assertEqual(found[0]["channel_id"], "channel123")

    def test_search_deduplicates_video_ids_across_queries(self):
        payload = {"items": [{
            "id": {"videoId": "same"},
            "snippet": {"title": "GTA 6", "channelTitle": "Creator"},
        }]}
        with patch("auto_clipper.urllib.request.urlopen", return_value=FakeResponse(payload)):
            found = auto_clipper.discover_reusable_youtube_sources(
                auto_clipper.APIConfig(youtube_api_key="test-key"), ["GTA 6", "GTA VI"], 5
            )
        self.assertEqual(len(found), 1)

    def test_save_is_atomic_format_and_does_not_approve_candidates(self):
        candidate = {"video_id": "video123", "rights_status": "review_required", "download_allowed": False}
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "source_candidates.json"
            auto_clipper.save_source_candidates([candidate], output)
            raw = output.read_text(encoding="utf-8")
            self.assertTrue(raw.endswith("\n"))
            saved = json.loads(raw)
            self.assertEqual(saved["candidates"][0]["rights_status"], "review_required")
            self.assertFalse(saved["candidates"][0]["download_allowed"])
            self.assertIn("Manual clearance", saved["policy"])


if __name__ == "__main__":
    unittest.main()
