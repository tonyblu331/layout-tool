# Optional headless CAD analysis

Run from the repository root. Use a separate Python 3.12 environment with CadQuery 2.7.0 and VTK 9.3.1.
The Maya script stays dependency-free. The CAD module produces evidence and proposed transforms.
It does not write rotation keys to Maya.

```python
import cad_motion as cad

parts = {str(i): s for i, s in enumerate(cad.cq.Shape.importBrep("assembly.brep").Solids())
         if s.Faces()}
for mate in cad.candidates(parts):
    report = cad.extraction(parts, mate["shaft"], mate["pivot"], mate["axis"],
                            degrees=90, travel=mate["engagement"] + 2)
    print(mate, report)
```

- Candidate joints require coaxial cylindrical faces, opposite material sides, similar radii
  and axial engagement. One candidate per pair. No names required. Review before grouping.
  A cylinder alone cannot distinguish a bearing, an interference fit and a threaded joint.
- `triangles` accepts world vertices and zero-based triangle indices. `contact` tests surfaces
  at one pose. For CAD, `classify` returns broad-phase, mesh and solid contact flags.
  Only the last flag includes model-space tolerance and solid containment.
- `screw` emits a world matrix for column vectors. Sample the same curve backwards to return.
  For each interval, the maximum displacement from its midpoint is bounded by the hypotenuse
  of the axial half-travel and the maximum circular chord at the farthest bounding-box corner.
  Cap the half-angle at pi before computing the chord. This also handles multiple turns.
  `sweep` subdivides when CAD separation cannot exclude contact. Budget exhaustion means
  unresolved. `extraction` withholds the final matrix unless all stationary bodies clear.
- `pin_exit` specializes full, coaxial cylindrical pins. It compares the pin against an ideal
  cylinder by volume and both Boolean differences, then intersects its entire swept cylinder
  with every other solid. This permits surface sliding. No volume overlap within tolerance
  does not establish physical extractability, friction, clearances or manufacturing fit.
  Use valid closed solids and consistent units. Linear tolerances are in model units, volume
  tolerances in cubed units. CAD kernel tolerances and invalid topology can affect results.

### Reproduce the CAD runs

These commands use the FreeCAD and Open CASCADE sample data installed on the test host.
Use a fresh output directory. Source models are not bundled.

```sh
python -m pip install cadquery==2.7.0 vtk==9.3.1
PYTHONPATH=/usr/lib/freecad-python3/lib /usr/bin/python3 export_excavator.py /tmp/exc
python cad_bench.py excavator /tmp/exc
python cad_bench.py Motor-c
python cad_bench.py Axis_of_bearing
python -m unittest -v
```

See [run data](../results/) for pair counts, detected axes, disagreement pairs and motion probes.
Keys such as box1_mesh0_cad1 indicate broad overlap, no triangle intersection and CAD contact.
CAD distance uses a 0.000001 threshold. The static benchmark rejects disjoint boxes first.
Each generic motion probe tests one shaft against its matched bore, with 90 degrees of rotation
and signed travel of engagement plus two units. These probes are not complete disassembly plans.
The excavator tilt and pin exit checks include all other bodies.
