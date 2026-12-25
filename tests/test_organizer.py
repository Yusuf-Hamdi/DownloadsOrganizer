"""Exercise the organizer using disposable downloads, never the user's folder."""

import logging
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from watchdog.events import FileMovedEvent

from classifier import classify_file, is_temporary_or_ignored
from config import ALL_CATEGORIES
from monitor import DownloadsEventHandler
from organizer import DownloadsOrganizer


class OrganizerTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name).resolve()
        self.logger = logging.getLogger('organizer.tests')
        self.organizer = DownloadsOrganizer(
            self.root, self.logger, stability_interval=0.001, stability_checks=1
        )

    def put(self, name, content=b'example'):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def test_classifies_case_insensitively_and_falls_back_to_other(self):
        examples = {
            'photo.JPG': 'Images',
            'movie.mkv': 'Videos',
            'invoice.PDF': 'Documents',
            'budget.csv': 'Spreadsheets',
            'talk.pptx': 'Presentations',
            'music.flac': 'Audio',
            'source.tar.gz': 'Archives',
            'setup.msi': 'Applications',
            'example.py': 'Programming',
            'opaque.unknown': 'Other',
            'LICENSE': 'Other',
        }
        for name, category in examples.items():
            with self.subTest(name=name):
                self.assertEqual(classify_file(self.root / name), category)

    def test_skips_incomplete_downloads_and_reserved_names(self):
        for name in (
            'image.png.crdownload', 'movie.PART', 'work.tmp.zip',
            'Unconfirmed 42', '~$draft.docx', 'Desktop.ini', '.env', 'STOP',
        ):
            with self.subTest(name=name):
                path = self.put(name)
                self.assertTrue(is_temporary_or_ignored(path, self.root))
                self.assertIsNone(self.organizer.process_file(path))
                self.assertTrue(path.exists())

    def test_preview_leaves_the_directory_unchanged(self):
        source = self.put('draft.pdf')
        self.organizer.dry_run = True
        with self.assertLogs(self.logger, level='INFO') as logs:
            self.assertEqual(self.organizer.scan_directory(), 1)
        self.assertIn(str(self.root / 'Documents' / 'draft.pdf'), ' '.join(logs.output))
        self.assertEqual(list(self.root.iterdir()), [source])
        self.assertEqual(source.read_bytes(), b'example')

    def test_scan_only_moves_top_level_files(self):
        source = self.put('photo.jpg')
        nested = self.put('personal/notes.pdf')
        self.assertEqual(self.organizer.scan_directory(), 1)
        self.assertFalse(source.exists())
        self.assertEqual((self.root / 'Images/photo.jpg').read_bytes(), b'example')
        self.assertTrue(nested.exists())
        self.assertTrue(all((self.root / name).is_dir() for name in ALL_CATEGORIES))
        self.assertEqual(self.organizer.scan_directory(), 0)

    def test_collision_preserves_files_and_compound_extension(self):
        original = self.put('Archives/data.tar.gz', b'original')
        prior = self.put('Archives/data (1).tar.gz', b'prior')
        incoming = self.put('data.tar.gz', b'incoming')
        moved = self.organizer.process_file(incoming)
        self.assertEqual(moved, self.root / 'Archives/data (2).tar.gz')
        self.assertEqual(moved.read_bytes(), b'incoming')
        self.assertEqual(original.read_bytes(), b'original')
        self.assertEqual(prior.read_bytes(), b'prior')

    def test_unstable_file_is_left_in_place(self):
        source = self.put('busy.mp4')
        with patch.object(self.organizer, 'wait_for_download_completion', return_value=False):
            self.assertIsNone(self.organizer.process_file(source))
        self.assertTrue(source.exists())

    def test_browser_rename_dispatches_the_completed_file(self):
        pending = self.put('report.pdf.part')
        completed = pending.rename(self.root / 'report.pdf')
        handler = DownloadsEventHandler(self.organizer, self.logger)
        try:
            handler.on_moved(FileMovedEvent(str(pending), str(completed)))
        finally:
            handler.shutdown()
        self.assertFalse(completed.exists())
        self.assertEqual((self.root / 'Documents/report.pdf').read_bytes(), b'example')


if __name__ == '__main__':
    unittest.main()
