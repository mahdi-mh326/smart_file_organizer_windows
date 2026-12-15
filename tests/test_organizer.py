
import unittest
import tempfile
from pathlib import Path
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






if __name__ == "__main__":
    unittest.main()
