
import errno
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from organizer import Organizer


class TestOrganizer(unittest.TestCase):

    def setUp(self):
        self.organizer = Organizer()

    def test_jpg_is_photos(self):
        result = self.organizer.category_for(Path("photo.jpg"))
        self.assertEqual(result, "Photos")

    def test_pdf_is_documents(self):
        result = self.organizer.category_for(Path("report.pdf"))
        self.assertEqual(result, "Documents")

    def test_unknown_extension_is_others(self):
        result = self.organizer.category_for(Path("unknown.xyz"))
        self.assertEqual(result, "Others")

    
    def test_preview_does_not_move_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            test_file = root / "photo.jpg"
            test_file.write_text("test image")

            result = self.organizer.organize_one(
                test_file,
                root,
                preview=True,
                by_date=False
            )

            self.assertTrue(test_file.exists())
            self.assertIn("[PREVIEW]", result)

    
    def test_organize_one_moves_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            test_file = root / "report.pdf"
            test_file.write_text("test document")

            result = self.organizer.organize_one(
                test_file,
                root,
                preview=False,
                by_date=False
            )

            expected_file = root / "Documents" / "report.pdf"

            self.assertFalse(test_file.exists())
            self.assertTrue(expected_file.exists())
            self.assertIn("[MOVED]", result)

    
    def test_existing_filename_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            documents_dir = root / "Documents"
            documents_dir.mkdir()

            existing_file = documents_dir / "report.pdf"
            existing_file.write_text("old document")

            new_file = root / "report.pdf"
            new_file.write_text("new document")

            self.organizer.organize_one(
                new_file,
                root,
                preview=False,
                by_date=False
            )

            renamed_file = documents_dir / "report_1.pdf"

            self.assertTrue(existing_file.exists())
            self.assertTrue(renamed_file.exists())

            self.assertEqual(
                existing_file.read_text(),
                "old document"
            )

            self.assertEqual(
                renamed_file.read_text(),
                "new document"
            )

    def test_multiple_filename_collisions(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            documents_dir = root / "Documents"
            documents_dir.mkdir()

            (documents_dir / "report.pdf").write_text("original")
            (documents_dir / "report_1.pdf").write_text("first copy")

            new_file = root / "report.pdf"
            new_file.write_text("second copy")

            self.organizer.organize_one(
                new_file,
                root,
                preview=False,
                by_date=False
            )

            final_file = documents_dir / "report_2.pdf"

            self.assertTrue(final_file.exists())
            self.assertEqual(final_file.read_text(), "second copy")
            self.assertEqual(
                (documents_dir / "report.pdf").read_text(),
                "original"
            )
            self.assertEqual(
                (documents_dir / "report_1.pdf").read_text(),
                "first copy"
            )

    
    def test_only_direct_child_files_are_organized(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            subfolder = root / "MyFolder"
            subfolder.mkdir()

            nested_file = subfolder / "photo.jpg"
            nested_file.write_text("nested image")

            results = self.organizer.organize(
                root,
                preview=False,
                by_date=False
            )

            self.assertEqual(results["count"], 0)
            self.assertTrue(nested_file.exists())

    def test_permission_error_returns_friendly_message(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            test_file = root / "report.pdf"
            test_file.write_text("secret")

            with patch("organizer.os.rename", side_effect=PermissionError(errno.EACCES, "Access is denied")):
                result = self.organizer.organize_one(test_file, root, preview=False, by_date=False)

            self.assertIsNotNone(result)
            self.assertTrue(result.startswith("[ERROR]"))
            self.assertIn("report.pdf", result)
            self.assertIn("Permission denied", result)
            self.assertTrue(test_file.exists())

    def test_locked_file_error_returns_friendly_message(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            test_file = root / "sheet.xlsx"
            test_file.write_text("locked content")

            locked_exc = PermissionError(errno.EACCES, "The process cannot access the file because it is being used by another process")
            locked_exc.winerror = 32

            with patch("organizer.os.rename", side_effect=locked_exc):
                result = self.organizer.organize_one(test_file, root, preview=False, by_date=False)

            self.assertIsNotNone(result)
            self.assertTrue(result.startswith("[ERROR]"))
            self.assertIn("sheet.xlsx", result)
            self.assertIn("in use or locked", result)
            self.assertTrue(test_file.exists())

    def test_file_not_found_during_move_returns_friendly_message(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            test_file = root / "vanished.txt"
            test_file.write_text("temporary")

            with patch("organizer.os.rename", side_effect=FileNotFoundError(errno.ENOENT, "No such file or directory")):
                result = self.organizer.organize_one(test_file, root, preview=False, by_date=False)

            self.assertIsNotNone(result)
            self.assertTrue(result.startswith("[ERROR]"))
            self.assertIn("vanished.txt", result)
            self.assertIn("File not found", result)

    def test_file_exists_error_exhausting_retries_returns_friendly_message(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            test_file = root / "report.pdf"
            test_file.write_text("content")

            with patch("organizer.os.rename", side_effect=FileExistsError(errno.EEXIST, "File exists")):
                result = self.organizer.organize_one(test_file, root, preview=False, by_date=False)

            self.assertIsNotNone(result)
            self.assertTrue(result.startswith("[ERROR]"))
            self.assertIn("report.pdf", result)
            self.assertIn("already exists", result)
            self.assertTrue(test_file.exists())

    def test_os_error_disk_failure_returns_friendly_message(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            test_file = root / "video.mp4"
            test_file.write_text("video data")

            with patch("organizer.os.rename", side_effect=OSError(errno.ENOSPC, "No space left on device")):
                result = self.organizer.organize_one(test_file, root, preview=False, by_date=False)

            self.assertIsNotNone(result)
            self.assertTrue(result.startswith("[ERROR]"))
            self.assertIn("video.mp4", result)
            self.assertIn("Unable to complete file operation", result)
            self.assertNotIn("No space left on device", result)
            self.assertTrue(test_file.exists())

    def test_destination_directory_creation_failure(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            test_file = root / "photo.jpg"
            test_file.write_text("image data")

            with patch("pathlib.Path.mkdir", side_effect=PermissionError(errno.EACCES, "Permission denied")):
                result = self.organizer.organize_one(test_file, root, preview=False, by_date=False)

            self.assertIsNotNone(result)
            self.assertTrue(result.startswith("[ERROR]"))
            self.assertIn("photo.jpg", result)
            self.assertIn("destination folder", result)
            self.assertTrue(test_file.exists())

    def test_destination_directory_blocked_by_existing_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "Documents").write_text("file blocking directory")
            test_file = root / "report.pdf"
            test_file.write_text("pdf content")

            result = self.organizer.organize_one(test_file, root, preview=False, by_date=False)

            self.assertIsNotNone(result)
            self.assertTrue(result.startswith("[ERROR]"))
            self.assertIn("report.pdf", result)
            self.assertIn("destination folder", result)
            self.assertTrue(test_file.exists())

    def test_one_failed_file_does_not_stop_other_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            bad_file = root / "locked.pdf"
            good_file = root / "photo.jpg"
            bad_file.write_text("locked")
            good_file.write_text("image")

            real_rename = __import__("os").rename

            def selective_rename(src, dst):
                if Path(src).name == "locked.pdf":
                    raise PermissionError(errno.EACCES, "Access is denied")
                return real_rename(src, dst)

            with patch("organizer.os.rename", side_effect=selective_rename):
                results = self.organizer.organize(root, preview=False, by_date=False)

            self.assertEqual(results["count"], 1)
            self.assertEqual(results["errors"], 1)
            self.assertTrue(bad_file.exists())
            self.assertFalse(good_file.exists())
            self.assertTrue((root / "Photos" / "photo.jpg").exists())
            self.assertTrue(any(m.startswith("[ERROR] locked.pdf") for m in results["messages"]))
            self.assertTrue(any(m.startswith("[MOVED] photo.jpg") for m in results["messages"]))

    def test_preview_mode_handles_stat_error_gracefully(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            test_file = root / "photo.jpg"
            test_file.write_text("image")

            with patch("pathlib.Path.stat", side_effect=PermissionError(errno.EACCES, "Access is denied")):
                result = self.organizer.organize_one(test_file, root, preview=True, by_date=True)

            self.assertIsNotNone(result)
            self.assertTrue(result.startswith("[ERROR]"))
            self.assertIn("photo.jpg", result)
            self.assertTrue(test_file.exists())

    def test_organize_root_iterdir_permission_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)

            with patch("pathlib.Path.iterdir", side_effect=PermissionError(errno.EACCES, "Access is denied")):
                results = self.organizer.organize(root, preview=False, by_date=False)

            self.assertEqual(results["count"], 0)
            self.assertEqual(results["errors"], 1)
            self.assertEqual(len(results["messages"]), 1)
            self.assertTrue(results["messages"][0].startswith("[ERROR]"))
            self.assertIn("Permission denied", results["messages"][0])

    def test_organize_root_iterdir_file_not_found_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "missing_folder"

            with patch("pathlib.Path.iterdir", side_effect=FileNotFoundError(errno.ENOENT, "No such file or directory")):
                results = self.organizer.organize(root, preview=False, by_date=False)

            self.assertEqual(results["count"], 0)
            self.assertEqual(results["errors"], 1)
            self.assertEqual(len(results["messages"]), 1)
            self.assertTrue(results["messages"][0].startswith("[ERROR]"))
            self.assertIn("not found", results["messages"][0])

    def test_preview_mode_handles_relative_path_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            test_file = root / "photo.jpg"
            test_file.write_text("image")
            outside_destination = Path(temp_dir).parent / "outside" / "photo.jpg"

            with patch.object(self.organizer, "destination_for", return_value=outside_destination):
                result = self.organizer.organize_one(test_file, root, preview=True, by_date=False)

            self.assertIsNotNone(result)
            self.assertTrue(result.startswith("[ERROR]"))
            self.assertIn("photo.jpg", result)
            self.assertIn("destination path", result)
            self.assertTrue(test_file.exists())






if __name__ == "__main__":
    unittest.main()
