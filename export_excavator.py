"""Run with system FreeCAD Python on the bundled AssemblyExample."""
import sys
from pathlib import Path
import FreeCAD
import Part

dest = Path(sys.argv[1])
dest.mkdir(exist_ok=True)
doc = FreeCAD.openDocument('/usr/share/freecad/examples/examples/AssemblyExample.FCStd')
for obj in doc.Objects:
    if obj.TypeId == 'App::Link':
        obj.Shape.exportBrep(str(dest / (obj.Name+'.brep')))
