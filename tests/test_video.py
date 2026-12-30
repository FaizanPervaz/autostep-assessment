"""What a model saw in frames taken from the video files is shown beside the action trace, from stored replies."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from sop import cli

ROOT = Path(__file__).resolve().parent.parent
STORED = ROOT / "fixtures" / "t2" / "video"


class VideoTest(unittest.TestCase):
    def run_tool(self, *options):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            code = cli.main([str(ROOT / "fixtures" / "t2" / "wonderbread"), "--out", folder, *options])
            self.assertEqual(code, 0)
            return (json.loads(Path(folder, "t2.json").read_text(encoding="utf-8")),
                    Path(folder, "t2.md").read_text(encoding="utf-8"),
                    Path(folder, "t2_detail.md").read_text(encoding="utf-8"))

    def test_each_stored_video_reading_is_shown_with_what_it_shares_with_the_clicks(self):
        stored = sorted(STORED.glob("*.json"))
        result, page, detail = self.run_tool()
        read = result["video"]["from_files"]
        self.assertEqual(len(read), len(stored))
        self.assertGreaterEqual(len(read), 3)
        for demo in read:
            self.assertLessEqual(demo["agreement"]["also_named_from_frames"], demo["agreement"]["click_targets_in_trace"])
            self.assertIn(f"## From the video file: {demo['instance']}", detail)
        self.assertNotIn("video files were not read", page)

    def test_the_example_from_all_the_demonstrations_shows_them_too(self):
        example = json.loads((ROOT / "examples" / "t2_wonderbread.json").read_text(encoding="utf-8"))
        self.assertEqual(len(example["video"]["from_files"]), len(sorted(STORED.glob("*.json"))))

    def test_switched_off_nothing_of_it_is_shown(self):
        result, _, detail = self.run_tool("--vision", "off")
        self.assertNotIn("from_files", result["video"])
        self.assertNotIn("From the video file", detail)


if __name__ == "__main__":
    unittest.main()
