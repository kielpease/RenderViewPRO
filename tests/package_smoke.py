"""Install and remove the built ZIP in a temporary local extension repository."""
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy

ROOT = Path(__file__).resolve().parents[1]
archive = ROOT / "dist" / "renderview_pro-0.0.13.zip"
assert archive.is_file(), "Build the extension ZIP first"
repos = bpy.context.preferences.extensions.repos
module = "renderview_m0_test"
package = "renderview_pro"
addon = f"bl_ext.{module}.{package}"
with TemporaryDirectory() as directory:
    repo = repos.new(name="RenderView M0 Test", module=module, custom_directory=directory)
    assert Path(repo.directory) == Path(directory)
    index = next(i for i, item in enumerate(repos) if item.module == module)
    try:
        assert bpy.ops.extensions.package_install_files(
            filepath=str(archive), repo=module, enable_on_install=True,
        ) == {'FINISHED'}
        assert (Path(directory) / package / "blender_manifest.toml").is_file()
        assert addon in bpy.context.preferences.addons
        bpy.ops.renderview_pro.open.get_rna_type()
        bpy.ops.renderview_pro.render.get_rna_type()
        assert bpy.ops.extensions.package_uninstall(
            repo_index=index, repo_directory=directory, pkg_id=package,
        ) == {'FINISHED'}
        assert addon not in bpy.context.preferences.addons
        assert not (Path(directory) / package).exists()
    finally:
        repos.remove(repo)
print("PASS install from disk, enable and uninstall in a temporary extension repository")
