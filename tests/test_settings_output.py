"""Portable output templates, with no Blender import."""
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / 'renderview_pro/render_settings/output.py'
spec = importlib.util.spec_from_file_location('output', path)
output = importlib.util.module_from_spec(spec)
spec.loader.exec_module(output)


class OutputNames(unittest.TestCase):
    def test_separator_and_padding(self):
        self.assertEqual(output.sequence_template('//shot', '.png'), '//shot_####')
        self.assertEqual(output.sequence_template('//shot_', '.png', '.'), '//shot.####')
        self.assertEqual(output.sequence_template('//shot_####', '.png', ''), '//shot####')
        self.assertEqual(output.sequence_template('//shot.##_beauty.png', '.png'), '//shot_##_beauty')

    def test_directories_and_extensions(self):
        self.assertEqual(output.sequence_template('C:\\renders\\', '.png'), 'C:\\renders\\render_####')
        self.assertEqual(output.sequence_template('//shot.png', '.png'), '//shot_####')
        self.assertEqual(output.sequence_template('//shot.png', '.png', use_extension=False), '//shot_####.png')
        self.assertEqual(output.sequence_template('//my.scene/shot', '.exr'), '//my.scene/shot_####')

    def test_invalid_separator(self):
        with self.assertRaises(ValueError):
            output.sequence_template('//shot', '.png', '/')


if __name__ == '__main__':
    unittest.main()
