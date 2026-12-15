"""Bundle the host-independent core and sidebar into an installable add-on."""

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

root = Path(__file__).resolve().parent.parent
out = root / "dist" / "Layout-Tool-Blender.zip"
out.parent.mkdir(exist_ok=True)
with ZipFile(out, "w", ZIP_DEFLATED) as z:
    z.write(root / "blender_addon" / "panel.py", "layout_tool_blender/__init__.py")
    for name in [
        "__init__",
        "core",
        "blender_layout",
        "gauge",
        "clip",
        "checks",
        "rig",
        "review",
    ]:
        z.write(
            root / "layout_tool" / (name + ".py"),
            "layout_tool_blender/layout_tool/" + name + ".py",
        )
    z.write(root / "LICENSE", "layout_tool_blender/LICENSE")
print(out)
