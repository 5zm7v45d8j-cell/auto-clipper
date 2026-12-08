import json
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from source_discovery import discover, search_youtube_creative_commons, write_candidates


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
    def test_search_requests_creative_commons_and_returns_review_only(self):
        captured = {}

        def opener(request, timeout):
            captured["query"] = parse_qs(urlparse(request.full_url).query)
            captured["timeout"] = timeout
            return FakeResponse({"items": [{
                "id": {"videoId": "abc123"},
                "snippet": {"title": "GTA 6 gameplay", "channelTitle": "Creator", "channelId": "UC1"},
            }]})

        results = search_youtube_creative_commons("GTA 6", "test-key", opener=opener)
        self.assertEqual(captured["query"]["videoLicense"], ["creativeCommon"])
        self.assertEqual(results[0]["rights_status"], "review_required")
        self.assertFalse(results[0]["download_allowed"])
        self.assertEqual(results[0]["channel_id"], "UC1")

    def test_discover_deduplicates_results(self):
        def fake_search(query, api_key, max_results):
            return [{"video_id": "same", "discovery_query": query}]
        results = discover(["GTA 6", "GTA VI"], "key", search_fn=fake_search)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["discovery_query"], "GTA 6")

    def test_write_candidates_never_marks_sources_approved(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "candidates.json"
            write_candidates([{
                "video_id": "abc",
                "rights_status": "review_required",
                "download_allowed": False,
            }], output)
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertIn("manual rights verification", payload["policy"])
            self.assertEqual(payload["candidates"][0]["rights_status"], "review_required")
            self.assertFalse(payload["candidates"][0]["download_allowed"])


if __name__ == "__main__":
    unittest.main()
