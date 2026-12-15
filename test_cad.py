import unittest
import math
try:
    import cad_motion as m
except ModuleNotFoundError as e:
    if e.name not in ("numpy","cadquery","vtk"):
        raise
    raise unittest.SkipTest("Optional CAD dependencies unavailable")


class Motion(unittest.TestCase):
    def test_mid_arc(self):
        # Small obstacle at 45 degrees is invisible at start, midpoint and end.
        part = m.cq.Solid.makeSphere(.2, (10,0,0), angleDegrees1=-90)
        point = math.sqrt(50)
        obstacle = m.cq.Solid.makeSphere(.2,(point,point,.25),angleDegrees1=-90)
        args = (0,0,0),(0,0,2),180,1
        self.assertEqual(m.sweep(part,obstacle,*args,budget=1)["status"],"unresolved")
        self.assertEqual(m.sweep(part,obstacle,*args)["status"],"contact")
        self.assertEqual(m.sweep(part,obstacle,(0,0,0),(0,0,1),-180,1)["status"],"clear")
        a,b = m.mesh(part),m.mesh(obstacle)
        for t in (0,.5,1):
            self.assertFalse(m.contact(a,b,m.screw(*args,t)))
        self.assertTrue(m.contact(a,b,m.screw(*args,.25)))

    def test_cylinder(self):
        pin = m.cq.Solid.makeCylinder(1,4)
        bore = m.cq.Solid.makeCylinder(2,4).cut(pin)
        scene = {"A":pin,"B":bore}
        j, = m.candidates(scene)
        self.assertEqual((j["shaft"],j["bore"]),("A","B"))
        scene["cap"] = m.cq.Solid.makeCylinder(2,1,(0,0,5))
        exits = [m.pin_exit(scene,j,sign) for sign in (-1,1)]
        self.assertEqual(sorted(e["status"] for e in exits),["blocked","no_volume_overlap"])
        self.assertFalse(list(m.candidates({"A":pin,"B":bore.translate((.1,0,0))})))

    def test_mesh_containment(self):
        inner = m.cq.Solid.makeBox(1,1,1,(1,1,1))
        outer = m.cq.Solid.makeBox(4,4,4)
        self.assertFalse(m.contact(m.mesh(inner),m.mesh(outer)))
        self.assertEqual(m.sweep(inner,outer,(0,0,0),(0,0,1),0,0)["status"],"contact")

    def test_invalid(self):
        with self.assertRaises(ValueError):
            m.screw((0,0,0),(0,0,0),30,1,1)
        with self.assertRaises(ValueError):
            m.triangles([(0,0,0)],[(0,1,2)])

    def test_scene_guard(self):
        a = m.cq.Solid.makeBox(1,1,1)
        b = a.translate((4,0,0))
        c = a.translate((0,4,0))
        scene = dict(a=a,b=b,c=c)
        result = m.extraction(scene,"a",(0,0,0),(1,0,0),360,8)
        self.assertIsNone(result["transform"])
        self.assertEqual(result["checks"]["b"]["status"], "contact")
        self.assertEqual(result["checks"]["c"]["status"], "clear")
        self.assertEqual(m.classify(a,b,m.mesh(a),m.mesh(b)),(False,False,False))
