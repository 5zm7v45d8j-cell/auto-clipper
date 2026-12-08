import os
import unittest
from unittest.mock import patch

from auto_clipper import ClipperConfig, video_encoder_args


class VideoEncoderTests(unittest.TestCase):
    def setUp(self):
        self.config = ClipperConfig()

    def test_defaults_to_software_encoder(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(video_encoder_args(self.config), [
                "-c:v", "libx264", "-preset", self.config.preset, "-crf", str(self.config.crf)
            ])

    def test_selects_nvidia_nvenc_when_enabled(self):
        with patch.dict(os.environ, {"FFMPEG_VIDEO_ENCODER": "h264_nvenc"}):
            self.assertEqual(video_encoder_args(self.config), [
                "-c:v", "h264_nvenc", "-preset", "p5", "-cq", "20", "-b:v", "0"
            ])

    def test_rejects_invalid_nvenc_quality(self):
        with patch.dict(os.environ, {"FFMPEG_VIDEO_ENCODER": "h264_nvenc", "NVENC_CQ": "99"}):
            with self.assertRaises(ValueError):
                video_encoder_args(self.config)


if __name__ == "__main__":
    unittest.main()
