"""Check non-Windows import paths without loading native Windows libraries."""
from pathlib import Path
import sys
from unittest.mock import patch
import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
platform = sys.argv[-1]
assert platform in {'darwin', 'linux'}
with patch.object(sys, 'platform', platform):
    import renderview_pro as viewer
    assert 'renderview_pro.save_dialog' not in sys.modules
    assert viewer.window_size._user32 is None
    assert not viewer._use_windows_file_dialogs(bpy.context)
    viewer.register()
    bpy.ops.renderview_pro.save_image.get_rna_type()
    viewer.unregister()
print(f'PASS Blender {bpy.app.version_string} {bpy.app.build_hash!r}; simulated {platform} import/register/unregister; no Windows DLL imports; real OS testing pending')
