import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import h5p_bookmark_importer as app

class ImporterTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.template = self.root / "template.h5p"
        self.manifest = {"mainLibrary": "H5P.InteractiveVideo", "title": "Old",
                         "preloadedDependencies": [
                             {"machineName": k, "majorVersion": v[0], "minorVersion": v[1]}
                             for k, v in app.VERSION.items()]}
        self.content = {"interactiveVideo": {
            "video": {"files": [{"path": "videos/old.mp4"}], "textTracks": {}},
            "assets": {"bookmarks": [{"time": 3.38, "label": "Old"}],
                       "interactions": [{"example": True}], "endscreens": [{"time": 10}]},
            "summary": {"task": {}}}, "override": {"autoplay": False}}
        self.fixture()

    def fixture(self):
        with zipfile.ZipFile(self.template, "w") as z:
            z.writestr("h5p.json", json.dumps(self.manifest))
            z.writestr("content/content.json", json.dumps(self.content))
            z.writestr("content/videos/old.mp4", b"old")
            z.writestr("content/config.json", "{}")
            z.writestr("H5P.Video-1.6/library.json", "{}")

    def read(self, p):
        with zipfile.ZipFile(p) as z:
            return json.loads(z.read("content/content.json")), z.namelist()

    def test_create(self):
        video = self.root / "Training_v1.mp4"
        video.write_bytes(b"new")
        video.with_suffix(".bookmarks.txt").write_text("01:02 A & B\n00:00 Start\n", encoding="utf-8")
        self.assertEqual(app.main([str(video), "--template", str(self.template)]), 0)
        output = video.with_suffix(".h5p")
        data, names = self.read(output)
        iv = data["interactiveVideo"]
        self.assertEqual(iv["assets"]["bookmarks"], [{"time": 0, "label": "Start"}, {"time": 62, "label": "A &amp; B"}])
        self.assertEqual(iv["assets"]["interactions"], [])
        self.assertEqual(iv["assets"]["endscreens"], [])
        self.assertNotIn("summary", iv)
        self.assertNotIn("textTracks", iv["video"])
        self.assertNotIn("content/videos/old.mp4", names)
        self.assertNotIn("content/config.json", names)
        self.assertIn("H5P.Video-1.6/library.json", names)
        with zipfile.ZipFile(output) as z:
            self.assertEqual(z.read("content/videos/video.mp4"), b"new")
            self.assertEqual(json.loads(z.read("h5p.json"))["title"], "Training v1")
        self.assertEqual(app.main(["create", str(video), "--template", str(self.template)]), 2)

    def test_update(self):
        self.template.with_suffix(".bookmarks.txt").write_text("10 New\n10 New\n", encoding="utf-8")
        self.assertEqual(app.main([str(self.template)]), 0)
        data, names = self.read(self.template)
        self.assertEqual(data["interactiveVideo"]["assets"]["bookmarks"], [{"time": 10, "label": "New"}])
        self.assertEqual(data["interactiveVideo"]["assets"]["interactions"], [{"example": True}])
        self.assertIn("content/videos/old.mp4", names)
        self.assertEqual(app.main([str(self.template)]), 0)
        self.assertEqual(self.read(self.template)[0]["interactiveVideo"]["assets"]["bookmarks"], [{"time": 10, "label": "New"}])

    def test_export(self):
        original = self.template.read_bytes()
        self.assertEqual(app.main([str(self.template), "--export"]), 0)
        self.assertEqual(self.template.with_suffix(".bookmarks.txt").read_text(), "00:03 Old\n")
        self.assertEqual(self.template.with_suffix(".mp4").read_bytes(), b"old")
        self.assertEqual(self.template.read_bytes(), original)

    def export_fixture(self, entries, media):
        self.content["interactiveVideo"]["video"]["files"] = entries
        with zipfile.ZipFile(self.template, "w") as z:
            z.writestr("h5p.json", json.dumps(self.manifest))
            z.writestr("content/content.json", json.dumps(self.content))
            for path, data in media.items():
                z.writestr("content/" + path, data)

    def test_export_multiple_videos(self):
        entries = [
            {"path": "videos/a.mp4", "metadata": {"qualityName": "HD / High Quality"}},
            {"path": "videos/b.webm", "quality": {"label": "720p"}},
            {"path": "videos/c.mp4", "metadata": {"qualityName": "HD / High Quality"}},
            {"path": "videos/d.mp4"},
        ]
        self.export_fixture(entries, {e["path"]: bytes([i]) for i, e in enumerate(entries)})
        self.assertEqual(app.main(["export", str(self.template)]), 0)
        for i, name in enumerate(("template_1_HD_High_Quality.mp4", "template_2_720p.webm",
                                  "template_3_HD_High_Quality.mp4", "template_4.mp4")):
            self.assertEqual((self.root / name).read_bytes(), bytes([i]))
        self.assertEqual(self.template.with_suffix(".bookmarks.txt").read_text(), "00:03 Old\n")

    def test_export_mixed_sources(self):
        self.export_fixture([{"path": "https://example.com/video.mp4"},
                             {"path": "videos/local.webm", "metadata": {"qualityName": "HD"}}],
                            {"videos/local.webm": b"local"})
        self.assertEqual(app.main([str(self.template), "--export"]), 0)
        self.assertEqual(self.template.with_suffix(".webm").read_bytes(), b"local")

    def test_export_no_embedded_video(self):
        for entries in ([], [{"path": "https://example.com/video.mp4"}],
                        [{"path": "videos/missing.mp4"}]):
            self.export_fixture(entries, {})
            self.assertEqual(app.main([str(self.template), "--export"]), 2)
            self.assertFalse(self.template.with_suffix(".bookmarks.txt").exists())

    def test_export_overwrite_preflight(self):
        video = self.template.with_suffix(".mp4")
        video.write_bytes(b"existing")
        self.assertEqual(app.main([str(self.template), "--export"]), 2)
        self.assertEqual(video.read_bytes(), b"existing")
        self.assertFalse(self.template.with_suffix(".bookmarks.txt").exists())
        self.assertEqual(app.main([str(self.template), "--export", "--overwrite"]), 0)
        self.assertEqual(video.read_bytes(), b"old")
        self.assertEqual(self.template.with_suffix(".bookmarks.txt").read_text(), "00:03 Old\n")

    def test_export_timestamp_round_trip(self):
        times = [0, 5, 59, 95, 312, 3600, 3735, 7200]
        self.content["interactiveVideo"]["assets"]["bookmarks"] = [
            {"time": t, "label": "Chapter"} for t in times]
        self.fixture()
        self.assertEqual(app.main([str(self.template), "--export"]), 0)
        path = self.template.with_suffix(".bookmarks.txt")
        self.assertEqual(path.read_text().splitlines(), [
            f"{t} Chapter" for t in ("00:00", "00:05", "00:59", "01:35",
                                     "05:12", "60:00", "62:15", "120:00")])
        self.assertEqual([b["time"] for b in app.parse_bookmarks(path)], times)

    def test_export_empty_bookmarks(self):
        self.content["interactiveVideo"]["assets"]["bookmarks"] = []
        self.fixture()
        self.assertEqual(app.main([str(self.template), "--export"]), 0)
        self.assertEqual(self.template.with_suffix(".bookmarks.txt").read_bytes(), b"")

    def test_export_reject_alternative_output(self):
        for option in ("--output", "--bookmarks"):
            self.assertEqual(app.main([str(self.template), "--export", option, str(self.root / "other.txt")]), 2)
        self.assertFalse(self.template.with_suffix(".bookmarks.txt").exists())

    def test_reject_nested(self):
        self.manifest["mainLibrary"] = "H5P.CoursePresentation"
        self.fixture()
        self.template.with_suffix(".bookmarks.txt").write_text("0 Start\n")
        original = self.template.read_bytes()
        self.assertEqual(app.main([str(self.template), "--overwrite"]), 2)
        self.assertEqual(self.template.read_bytes(), original)

    def test_bookmark_input_existing(self):
        path = self.template.with_suffix(".bookmarks.txt")
        path.write_text("0 Replacement\n")
        self.assertEqual(app.main([str(path)]), 0)
        data, names = self.read(self.template)
        expected = self.content["interactiveVideo"].copy()
        expected["assets"] = dict(expected["assets"], bookmarks=[{"time": 0, "label": "Replacement"}])
        self.assertEqual(data["interactiveVideo"], expected)
        self.assertIn("content/config.json", names)

    def test_bookmark_input_create(self):
        path = self.root / "Training.v1.bookmarks.txt"
        path.write_text("0 Start\n")
        video = self.root / "Training.v1.webm"
        video.write_bytes(b"new")
        self.assertEqual(app.main([str(path), "--template", str(self.template)]), 0)
        output = self.root / "Training.v1.h5p"
        with zipfile.ZipFile(output) as z:
            self.assertEqual(z.read("content/videos/video.webm"), b"new")
        self.assertEqual(self.read(output)[0]["interactiveVideo"]["assets"]["bookmarks"], [{"time": 0, "label": "Start"}])

    def test_bookmark_input_missing_and_ambiguous(self):
        path = self.root / "Missing.bookmarks.txt"
        path.write_text("0 Start\n")
        self.assertEqual(app.main([str(path)]), 2)
        for extension in (".mp4", ".webm"):
            (self.root / ("Missing" + extension)).write_bytes(b"video")
        self.assertEqual(app.main([str(path)]), 2)
        self.assertFalse((self.root / "Missing.h5p").exists())

    def test_video_input_existing(self):
        video = self.template.with_suffix(".webm")
        video.write_bytes(b"replacement")
        self.template.with_suffix(".bookmarks.txt").write_text("0 Replacement\n")
        self.assertEqual(app.main([str(video)]), 0)
        data, names = self.read(self.template)
        iv = data["interactiveVideo"]
        self.assertEqual(iv["assets"], dict(self.content["interactiveVideo"]["assets"], bookmarks=[{"time": 0, "label": "Replacement"}]))
        self.assertEqual(iv["summary"], self.content["interactiveVideo"]["summary"])
        self.assertEqual(iv["video"]["textTracks"], {})
        self.assertNotIn("content/videos/old.mp4", names)
        self.assertIn("content/config.json", names)
        with zipfile.ZipFile(self.template) as z:
            self.assertEqual(z.read("content/videos/video.webm"), b"replacement")

    def test_video_input_missing_bookmarks(self):
        video = self.root / "Missing.mp4"
        video.write_bytes(b"video")
        self.assertEqual(app.main([str(video), "--template", str(self.template)]), 2)
        self.assertFalse(video.with_suffix(".h5p").exists())

    def test_existing_video_requires_valid_bookmarks(self):
        video = self.template.with_suffix(".mp4")
        video.write_bytes(b"replacement")
        original = self.template.read_bytes()
        self.assertEqual(app.main([str(video)]), 2)
        self.assertEqual(self.template.read_bytes(), original)
        bookmarks = video.with_suffix(".bookmarks.txt")
        bookmarks.write_text("invalid timestamp\n")
        self.assertEqual(app.main([str(video)]), 2)
        self.assertEqual(self.template.read_bytes(), original)

    def test_explicit_bookmarks_replace(self):
        video = self.template.with_suffix(".mp4")
        video.write_bytes(b"replacement")
        custom = self.root / "custom.txt"
        custom.write_text("4 New\n")
        self.assertEqual(app.main([str(video), "--bookmarks", str(custom)]), 0)
        self.assertEqual(self.read(self.template)[0]["interactiveVideo"]["assets"]["bookmarks"], [{"time": 4, "label": "New"}])

    def test_empty_bookmarks_are_valid(self):
        video = self.template.with_suffix(".mp4")
        video.write_bytes(b"replacement")
        video.with_suffix(".bookmarks.txt").write_text("\n")
        self.assertEqual(app.main([str(video)]), 0)
        self.assertEqual(self.read(self.template)[0]["interactiveVideo"]["assets"]["bookmarks"], [])

    def test_bookmark_only_replacement_and_config(self):
        path = self.template.with_suffix(".bookmarks.txt")
        path.write_text("5 Added\n")
        self.assertEqual(app.main([str(path)]), 0)
        data, names = self.read(self.template)
        self.assertEqual(data["interactiveVideo"]["assets"]["bookmarks"], [{"time": 5, "label": "Added"}])
        self.assertEqual(data["interactiveVideo"]["video"], self.content["interactiveVideo"]["video"])
        self.assertIn("content/config.json", names)
        self.assertEqual(app.main([str(self.template)]), 0)
        self.assertEqual(self.read(self.template)[0]["interactiveVideo"]["assets"]["bookmarks"], [{"time": 5, "label": "Added"}])

    def test_processing_guard(self):
        video = self.template.with_suffix(".mp4")
        video.write_bytes(b"replacement")
        original = self.template.read_bytes()
        with self.assertRaises(ValueError):
            app.process(self.template, self.template, None, video=video, overwrite=True)
        self.assertEqual(self.template.read_bytes(), original)

    def test_import_sorting_and_duplicates(self):
        path = self.template.with_suffix(".bookmarks.txt")
        path.write_text("10 Later\n2 Earlier\n10 Later\n10 Other\n")
        self.assertEqual(app.main([str(path)]), 0)
        self.assertEqual(self.read(self.template)[0]["interactiveVideo"]["assets"]["bookmarks"],
                         [{"time": 2, "label": "Earlier"}, {"time": 10, "label": "Later"},
                          {"time": 10, "label": "Other"}])

    def test_alternative_output_protected(self):
        path = self.template.with_suffix(".bookmarks.txt")
        path.write_text("0 New\n")
        output = self.root / "Other.h5p"
        output.write_bytes(b"existing")
        original = self.template.read_bytes()
        self.assertEqual(app.main([str(path), "--output", str(output)]), 2)
        self.assertEqual(output.read_bytes(), b"existing")
        self.assertEqual(app.main([str(path), "--output", str(output), "--overwrite"]), 0)
        self.assertEqual(self.template.read_bytes(), original)

    def test_timestamp(self):
        self.assertEqual(app.timestamp("1:02:03"), 3723)
        for value in ("1:60", "-1", "1.5", "1:2:3:4"):
            with self.assertRaises(ValueError):
                app.timestamp(value)

if __name__ == "__main__":
    unittest.main()
