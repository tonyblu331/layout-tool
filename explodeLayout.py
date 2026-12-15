"""Compatibility imports for the original Maya shelf and Python scripts."""

from layout_tool import plan, recognize, sample
from layout_tool.core import _nearest
from layout_tool.maya import (
    apply,
    apply_grid_explode,
    apply_radial_explode,
    apply_spherical_explode,
    create_ui,
    preview,
)

__all__ = [
    "plan",
    "recognize",
    "sample",
    "preview",
    "apply",
    "create_ui",
    "apply_grid_explode",
    "apply_radial_explode",
    "apply_spherical_explode",
    "_nearest",
]

if __name__ == "__main__":
    create_ui()
