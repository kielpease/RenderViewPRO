"""Run with standard Python; no Blender import required."""
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / 'renderview_pro' / 'render_settings' / 'frames.py'
spec = importlib.util.spec_from_file_location('frame_policy', path)
frames = importlib.util.module_from_spec(spec)
spec.loader.exec_module(frames)


class FrameSelection(unittest.TestCase):
    def test_ranges_and_duplicates(self):
        self.assertEqual(frames.parse_frames('1-4,5,8'), (1, 2, 3, 4, 5, 8))
        self.assertEqual(frames.parse_frames('8, 2-4, 3'), (2, 3, 4, 8))
        self.assertEqual(frames.parse_frames('-3--1,0'), (-3, -2, -1, 0))

    def test_invalid_and_bounded(self):
        for expression in ('', '1,', '5-2', 'a', '1;4', '1-10001', '1048575', '1.5'):
            with self.subTest(expression=expression), self.assertRaises(ValueError):
                frames.parse_frames(expression)

    def test_modes(self):
        self.assertEqual(frames.selected_frames('SINGLE', 7, 1, 9, 2, ''), (7,))
        self.assertEqual(frames.selected_frames('ALL', 7, 1, 8, 3, ''), (1, 4, 7))
        self.assertEqual(frames.selected_frames('CUSTOM', 7, 1, 9, 2, '1,8'), (1, 8))
        with self.assertRaises(ValueError):
            frames.selected_frames('ALL', 7, 1, 20000, 1, '')


if __name__ == '__main__':
    unittest.main()
