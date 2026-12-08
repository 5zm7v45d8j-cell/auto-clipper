import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pc_backend


class PCBackendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.queue = Path(self.temp.name) / "pending.json"
        self.clips = Path(self.temp.name) / "clips"
        self.clips.mkdir()
        self.queue.write_text(json.dumps({"clips": [{
            "clip_id": "clip-1",
            "output_file": str(self.clips / "sample.mp4"),
            "approval_status": "pending_approval",
            "rights_confirmed": False,
            "title": "Highlight",
        }]}), encoding="utf-8")
        self.queue_patch = patch.object(pc_backend, "QUEUE_FILE", self.queue)
        self.queue_patch.start()
        self.clips_patch = patch.object(pc_backend, "CLIPS_DIR", self.clips)
        self.clips_patch.start()

    def tearDown(self):
        self.clips_patch.stop()
        self.queue_patch.stop()
        self.temp.cleanup()

    def test_api_token_is_required_and_compared(self):
        with patch.dict(os.environ, {"AUTO_CLIPPER_API_TOKEN": "x" * 40}):
            pc_backend.require_token("Bearer " + "x" * 40)
            with self.assertRaises(Exception):
                pc_backend.require_token("Bearer wrong")

    def test_approval_requires_rights_confirmation(self):
        with self.assertRaises(pc_backend.HTTPException) as raised:
            pc_backend.set_clip_approval("clip-1", pc_backend.ApprovalRequest(
                approved=True, rights_confirmed=False
            ))
        self.assertEqual(raised.exception.status_code, 400)

    def test_approval_updates_queue_only_after_explicit_confirmation(self):
        result = pc_backend.set_clip_approval("clip-1", pc_backend.ApprovalRequest(
            approved=True, rights_confirmed=True
        ))
        saved = json.loads(self.queue.read_text(encoding="utf-8"))["clips"][0]
        self.assertEqual(result["approval_status"], "approved")
        self.assertTrue(saved["rights_confirmed"])

    def test_clip_path_rejects_files_outside_clip_directory(self):
        with self.assertRaises(pc_backend.HTTPException) as raised:
            pc_backend._clip_path({"output_file": str(Path(self.temp.name) / "outside.mp4")})
        self.assertEqual(raised.exception.status_code, 403)

    def test_clip_listing_does_not_expose_local_file_paths(self):
        result = pc_backend.list_clips()
        self.assertNotIn("output_file", result["clips"][0])


if __name__ == "__main__":
    unittest.main()
