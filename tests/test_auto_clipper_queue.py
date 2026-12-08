import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from auto_clipper import ClipSpec, update_approval_queue


class ApprovalQueueTests(unittest.TestCase):
    def make_spec(self):
        return ClipSpec(
            index=1, start=10.0, end=50.0, duration=40.0,
            peak_timestamp=20.0, score=0.9,
            output_file="clips_out/test_clip.mp4",
            title="Test clip", description="Description", tags=["Shorts"],
        )

    def test_adds_rendered_clip_as_pending_and_requires_rights(self):
        with TemporaryDirectory() as temp:
            queue_path = Path(temp) / "queue.json"
            added = update_approval_queue(queue_path, [self.make_spec()], "Streamer", Path(temp) / "source.mp4")
            queue = json.loads(queue_path.read_text(encoding="utf-8"))
            self.assertEqual(added, 1)
            self.assertEqual(queue["clips"][0]["approval_status"], "pending_approval")
            self.assertIs(queue["clips"][0]["rights_confirmed"], False)
            self.assertEqual(queue["clips"][0]["uploaded_targets"], [])

    def test_rejects_non_object_queue_entries(self):
        with TemporaryDirectory() as temp:
            queue_path = Path(temp) / "queue.json"
            queue_path.write_text('{"clips":["invalid"]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                update_approval_queue(queue_path, [self.make_spec()], "Streamer", Path(temp) / "source.mp4")

    def test_rerun_does_not_duplicate_or_reset_existing_decision(self):
        with TemporaryDirectory() as temp:
            queue_path = Path(temp) / "queue.json"
            source = Path(temp) / "source.mp4"
            spec = self.make_spec()
            update_approval_queue(queue_path, [spec], "Streamer", source)
            queue = json.loads(queue_path.read_text(encoding="utf-8"))
            queue["clips"][0]["approval_status"] = "approved"
            queue["clips"][0]["rights_confirmed"] = True
            queue_path.write_text(json.dumps(queue), encoding="utf-8")

            added = update_approval_queue(queue_path, [spec], "Streamer", source)
            saved = json.loads(queue_path.read_text(encoding="utf-8"))
            self.assertEqual(added, 0)
            self.assertEqual(len(saved["clips"]), 1)
            self.assertEqual(saved["clips"][0]["approval_status"], "approved")


if __name__ == "__main__":
    unittest.main()
