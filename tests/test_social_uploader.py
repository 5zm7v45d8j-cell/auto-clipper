import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import social_uploader


class SocialUploaderTests(unittest.TestCase):
    def test_load_queue_rejects_invalid_shape(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "queue.json"
            path.write_text('{"clips": "wrong"}', encoding="utf-8")
            with self.assertRaises(ValueError):
                social_uploader.load_queue(path)

    def test_load_queue_rejects_non_object_entries(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "queue.json"
            path.write_text('{"clips":["invalid"]}', encoding="utf-8")
            with self.assertRaises(ValueError):
                social_uploader.load_queue(path)

    def test_records_completed_upload_if_rights_were_revoked_mid_flight(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "queue.json"
            path.write_text('{"clips":[{"clip_id":"a","approval_status":"approved","rights_confirmed":false,"uploaded_targets":[]}]}', encoding="utf-8")
            social_uploader.save_queue_merged(path, {
                "a": {"uploaded_targets": ["youtube"], "requested_platforms": ["youtube"]}
            })
            clip = social_uploader.load_queue(path)["clips"][0]
            self.assertEqual(clip["approval_status"], "approved")
            self.assertEqual(clip["uploaded_targets"], ["youtube"])

    def test_save_queue_does_not_mark_uploaded_without_live_approval(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "queue.json"
            path.write_text('{"clips":[{"clip_id":"a","approval_status":"rejected","rights_confirmed":false,"uploaded_targets":[]}]}', encoding="utf-8")
            social_uploader.save_queue_merged(path, {
                "a": {"uploaded_targets": ["youtube"], "requested_platforms": ["youtube"]}
            })
            clip = social_uploader.load_queue(path)["clips"][0]
            self.assertEqual(clip["approval_status"], "rejected")
            self.assertEqual(clip["uploaded_targets"], ["youtube"])

    def test_save_queue_merges_without_replacing_clip_status(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "queue.json"
            path.write_text('{"clips":[{"clip_id":"a","approval_status":"approved","rights_confirmed":true,"uploaded_targets":[]}]}', encoding="utf-8")
            social_uploader.save_queue_merged(path, {
                "a": {
                    "uploaded_targets": ["youtube"],
                    "requested_platforms": ["youtube"],
                }
            })
            data = social_uploader.load_queue(path)
            clip = data["clips"][0]
            self.assertEqual(clip["approval_status"], "uploaded")
            self.assertEqual(clip["uploaded_targets"], ["youtube"])


if __name__ == "__main__":
    unittest.main()
