"""Optional CAD worker. Keep CadQuery and VTK outside Maya's interpreter."""
from itertools import combinations, product
import math
import numpy as np
import cadquery as cq
import vtk
from OCP.BRepAdaptor import BRepAdaptor_Surface
from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray


def bounds(s):
    b = s.BoundingBox()
    return [b.xmin,b.ymin,b.zmin,b.xmax,b.ymax,b.zmax]


def candidates(parts, tolerance=0.02):
    """Opposite cylindrical surfaces with overlapping axial spans, in model units."""
    if not math.isfinite(tolerance) or tolerance <= 0:
        raise ValueError("Positive tolerance required")
    faces = {}
    for name, shape in parts.items():
        faces[name] = []
        for f in shape.Faces():
            if f.geomType() != "CYLINDER":
                continue
            c = BRepAdaptor_Surface(f.wrapped).Cylinder()
            p = np.array(c.Location().Coord())
            u = np.array(c.Axis().Direction().Coord())
            a, b, lo, hi = f.uvBounds()
            point = f.positionAt((a+b)/2, (lo+hi)/2)
            outside = np.dot(f.normalAt(point).toTuple(), np.array(point.toTuple())-p) > 0
            faces[name].append((p,u,c.Radius(),lo,hi,outside))
    for left, right in combinations(parts, 2):
        for x,y in product(faces[left], faces[right]):
            p,u,r,lo,hi,out = x
            q,v,s,a,b,other = y
            if out == other or abs(r-s) > tolerance or abs(u@v) < 1-1e-8:
                continue
            ends = [q+v*t-p for t in (a,b)]
            error = max(np.linalg.norm(np.cross(e,u)) for e in ends)
            start, stop = sorted(e@u for e in ends)
            length = min(hi,stop)-max(lo,start)
            if length > tolerance and error <= tolerance:
                yield dict(shaft=left if out else right, bore=right if out else left,
                           pivot=p.tolist(), axis=u.tolist(), engagement=float(length),
                           radial_gap=float(s-r if out else r-s), axis_error=float(error))
                break


def triangles(vertices, indices):
    xyz = np.asarray(vertices, dtype=np.float64)
    ids = np.asarray(indices)
    if (xyz.ndim != 2 or xyz.shape[1] != 3 or not np.isfinite(xyz).all()
            or ids.ndim != 2 or ids.shape[1] != 3 or not ids.size
            or ids.dtype.kind not in "iu" or ids.min() < 0 or ids.max() >= len(xyz)):
        raise ValueError("Invalid triangle mesh")
    points = vtk.vtkPoints()
    points.SetData(numpy_to_vtk(xyz, deep=True))
    cells = vtk.vtkCellArray()
    cells.SetData(3, numpy_to_vtkIdTypeArray(ids.astype(np.int64).ravel(), deep=True))
    obj = vtk.vtkPolyData()
    obj.SetPoints(points)
    obj.SetPolys(cells)
    return obj


def mesh(s, angle=.2):
    points, faces = s.tessellate(.01, angle)
    return triangles([v.toTuple() for v in points], faces)


def contact(a, b, matrix=None):
    """Triangle surface intersection only. Nested solids need a separate test."""
    check = vtk.vtkCollisionDetectionFilter()
    for i, obj in enumerate((a,b)):
        transform = vtk.vtkMatrix4x4()
        if i == 0 and matrix is not None:
            transform.DeepCopy(np.asarray(matrix).ravel())
        check.SetMatrix(i, transform)
        check.SetInputData(i, obj)
    check.SetCollisionModeToFirstContact()
    check.Update()
    return bool(check.GetNumberOfContacts())


def screw(pivot, axis, degrees, travel, t):
    p, u = np.asarray(pivot, float), np.asarray(axis, float)
    if (p.shape != (3,) or u.shape != (3,) or not 0 <= t <= 1
            or not np.isfinite([*p,*u,degrees,travel]).all() or not 0 < math.hypot(*u) < math.inf):
        raise ValueError("Invalid screw motion")
    x,y,z = u = u / math.hypot(*u)
    k = np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    a = math.radians(degrees)*t
    r = np.eye(3) + math.sin(a)*k + (1-math.cos(a))*(k@k)
    return np.column_stack((r, p-r@p+u*travel*t)).tolist()+[[0.,0.,0.,1.]]


def sweep(moving, obstacle, pivot, axis, degrees, travel, *, margin=1e-6, budget=128):
    """Bound full intervals by maximum point travel from the midpoint."""
    screw(pivot,axis,degrees,travel,0)
    if not math.isfinite(margin) or margin < 0 or type(budget) is not int or budget < 1:
        raise ValueError("Invalid margin or budget")
    u = np.asarray(axis)/math.hypot(*axis)
    b = bounds(moving)
    radius = max(np.linalg.norm(np.cross(np.array(c)-pivot,u))
                 for c in product(*zip(b[:3],b[3:])))
    todo = [(0.,1.)]
    probes = 0
    while todo and probes < budget:
        lo,hi = todo.pop()
        mid = (lo+hi)/2
        part = moving
        if degrees:
            part = part.rotate(tuple(pivot),tuple(np.array(pivot)+u),degrees*mid)
        part = part.translate(tuple(u*travel*mid))
        distance = part.distance(obstacle)
        probes += 1
        if not math.isfinite(distance):
            raise ArithmeticError("Invalid CAD distance")
        if distance <= margin:
            return dict(status="contact", time=mid, probes=probes)
        h = (hi-lo)/2
        angle = min(math.pi,abs(math.radians(degrees))*h)
        if distance <= margin + math.hypot(2*radius*math.sin(angle/2),travel*h):
            if h < 1e-10:
                return dict(status="unresolved", probes=probes)
            todo.extend([(mid,hi),(lo,mid)])
    return dict(status="unresolved" if todo else "clear", probes=probes)


def pin_exit(parts, joint, sign=1, gap=1., volume_tol=1e-7):
    """Full round pin only. Coaxial rotation preserves the entire solid."""
    if sign not in (-1,1) or not math.isfinite(gap) or gap <= 0 or not 0 < volume_tol < math.inf:
        raise ValueError("Invalid exit parameters")
    name = joint["shaft"]
    pin = parts[name]
    u = np.array(joint["axis"], float)*sign
    u /= math.hypot(*u)
    p = np.array(joint["pivot"])
    sides = [f for f in pin.Faces() if f.geomType()=="CYLINDER"]
    if len(sides)!=1 or len(pin.Solids())!=1 or not pin.isValid():
        raise ValueError("Expected a single cylindrical pin")
    radius = BRepAdaptor_Surface(sides[0].wrapped).Cylinder().Radius()
    def span(s):
        box = bounds(s)
        values = [np.dot(np.array(c)-p,u) for c in product(*zip(box[:3],box[3:]))]
        return min(values),max(values)
    # End points come from the actual cylindrical face, independent of orientation.
    face = sides[0]
    cyl = BRepAdaptor_Surface(face.wrapped).Cylinder()
    origin = np.array(cyl.Location().Coord())
    direction = np.array(cyl.Axis().Direction().Coord())
    lo,hi = sorted(float((origin+direction*t-p)@u) for t in face.uvBounds()[2:])
    start = tuple(p+u*lo)
    model = cq.Solid.makeCylinder(radius,hi-lo,start,tuple(u))
    if (abs(pin.Volume()-model.Volume()) > volume_tol
            or pin.cut(model).Volume() > volume_tol or model.cut(pin).Volume() > volume_tol):
        raise ValueError("Pin differs from full coaxial cylinder")
    travel = float(max(span(s)[1] for s in parts.values())-lo+gap)
    envelope = cq.Solid.makeCylinder(radius,hi-lo+travel,start,tuple(u))
    blockers = {}
    for n,s in parts.items():
        if n == name:
            continue
        common = envelope.intersect(s)
        if not common.isValid():
            raise ArithmeticError("Invalid intersection")
        volume = abs(common.Volume())
        if volume > volume_tol:
            blockers[n] = volume
    return dict(status="blocked" if blockers else "no_volume_overlap", blockers=blockers,
                pivot=p.tolist(),axis=u.tolist(),travel=travel,shaft=name,volume_tol=volume_tol)


def classify(a, b, mesh_a, mesh_b, tolerance=1e-6):
    """Retain both observations. A triangle miss never overrides solid contact."""
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Invalid contact tolerance")
    x,y = bounds(a),bounds(b)
    broad = all(x[i] <= y[i+3]+tolerance and y[i] <= x[i+3]+tolerance for i in range(3))
    if not broad:
        return False,False,False
    hit = contact(mesh_a,mesh_b)
    distance = a.distance(b)
    if not math.isfinite(distance):
        raise ArithmeticError("Invalid distance")
    return True,hit,distance <= tolerance


def extraction(parts, name, pivot, axis, degrees, travel, **options):
    """Check a single candidate against every other stationary CAD body."""
    moving = parts[name]
    transform = screw(pivot,axis,degrees,travel,1)
    checks = {n:sweep(moving,s,pivot,axis,degrees,travel,**options)
              for n,s in parts.items() if n != name}
    clear = all(c["status"] == "clear" for c in checks.values())
    return dict(checks=checks,clear=clear,transform=transform if clear else None)
