"""Install and remove the built ZIP in a temporary local extension repository."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib

import bpy

ROOT = Path(__file__).resolve().parents[1]
version = tomllib.loads((ROOT / "renderview_pro" / "blender_manifest.toml").read_text(encoding="utf-8-sig"))["version"]
archive = ROOT / "dist" / f"renderview_pro-{version}.zip"
assert archive.is_file(), "Build the extension ZIP first"
repos = bpy.context.preferences.extensions.repos
module = "renderview_m0_test"
package = "renderview_pro"
addon = f"bl_ext.{module}.{package}"
with TemporaryDirectory(dir=ROOT / 'dist') as directory:
    repo = repos.new(name="RenderView M0 Test", module=module, custom_directory=directory)
    assert Path(repo.directory) == Path(directory)
    index = next(i for i, item in enumerate(repos) if item.module == module)
    try:
        assert bpy.ops.extensions.package_install_files(
            filepath=str(archive), repo=module, enable_on_install=True,
        ) == {'FINISHED'}
        assert (Path(directory) / package / "blender_manifest.toml").is_file()
        assert addon in bpy.context.preferences.addons
        preferences = bpy.context.preferences.addons[addon].preferences
        assert preferences.jpeg_quality == 95 and preferences.webp_lossless
        assert preferences.webp_quality == 90
        import importlib
        paths = importlib.import_module(addon + '.storage_paths')
        assert preferences.unsaved_image_directory == paths.default_unsaved_directory('Images')
        assert preferences.unsaved_slot_directory == paths.default_unsaved_directory('Slots')
        custom_images = Path(directory) / 'custom-unsaved-images'
        preferences.unsaved_image_directory = str(custom_images)
        assert paths.unsaved_images_root() == custom_images
        assert 'scene_window_focus' not in preferences.bl_rna.properties
        bpy.ops.renderview_pro.file_menu.get_rna_type()
        assert hasattr(bpy.types, 'RENDERVIEWPRO_PT_open_options')
        assert hasattr(bpy.types, 'RENDERVIEWPRO_PT_save_options')
        bpy.ops.renderview_pro.cleanup_recovery.get_rna_type()
        assert preferences.bl_rna.properties['use_windows_save_dialog'].name == 'Use Windows File Dialogs'
        assert preferences.use_windows_save_dialog is True
        preferences.use_windows_save_dialog = False
        assert preferences.use_windows_save_dialog is False
        bpy.ops.renderview_pro.open.get_rna_type()
        bpy.ops.renderview_pro.open_render_settings.get_rna_type()
        bpy.ops.renderview_pro.start_render_queue.get_rna_type()
        bpy.ops.renderview_pro.stop_render_queue.get_rna_type()
        bpy.ops.renderview_pro.render.get_rna_type()
        bpy.ops.renderview_pro.keep.get_rna_type()
        bpy.ops.renderview_pro.slot_select.get_rna_type()
        bpy.ops.renderview_pro.wipe.get_rna_type()
        bpy.ops.renderview_pro.open_guard.get_rna_type()
        assert not bpy.context.window_manager.renderview_pro_comparison.enabled
        assert preferences.slot_storage_directory == ''
        assert bpy.ops.extensions.package_uninstall(
            repo_index=index, repo_directory=directory, pkg_id=package,
        ) == {'FINISHED'}
        assert addon not in bpy.context.preferences.addons
        assert not hasattr(bpy.types.Scene, 'renderview_pro_settings')
        assert not (Path(directory) / package).exists()
    finally:
        repos.remove(repo)
print("PASS install from disk, enable and uninstall in a temporary extension repository")
