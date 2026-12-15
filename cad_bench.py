"""Run with python cad_bench.py PATH_TO_EXPORTED_EXCAVATOR."""
from pathlib import Path
import sys
import json
from itertools import combinations
from collections import Counter
import cad_motion as m



def run(parts):

    meshes = {n:m.mesh(s) for n,s in parts.items()}
    joints = list(m.candidates(parts))
    report = dict(solids=len(parts), faces=sum(len(s.Faces()) for s in parts.values()),
                  triangles=sum(t.GetNumberOfCells() for t in meshes.values()),
                  mates=joints, pairs=Counter(), discrepancies=[])
    for a,b in combinations(parts,2):
        broad,hit,touching = m.classify(parts[a],parts[b],meshes[a],meshes[b])
        report["pairs"][f"box{int(broad)}_mesh{int(hit)}_cad{int(touching)}"] += 1
        if hit != touching:
            report["discrepancies"].append([a,b])
    report["motion"] = []
    for j in joints:
        a,b = j["shaft"],j["bore"]
        for sign in (1,-1):
            args = j["pivot"],j["axis"],90,sign*(j["engagement"]+2)
            check = m.sweep(parts[a],parts[b],*args,budget=16)
            report["motion"].append(dict(pair=[a,b],sign=sign,**check))
    if "BasePin" in parts:
        pin = next(j for j in joints if j["shaft"] == "BasePin")
        # Pin tilted off its symmetry axis around the lower end of the base pin.
        report["tilt"] = m.extraction(parts,"BasePin",pin["pivot"],[1,0,0],25,0,budget=16)
        report["pin_exits"] = [m.pin_exit(parts,pin,sign) for sign in (1,-1)]
    return report


if __name__ == "__main__":
    root = Path('/usr/share/opencascade/data/occ')
    if sys.argv[1] == 'excavator':
        parts = {f.stem:m.cq.Shape.importBrep(str(f)) for f in sorted(Path(sys.argv[2]).glob('*.brep'))}
        assert len(parts)==13
    else:
        obj = m.cq.Shape.importBrep(str(root/(sys.argv[1]+'.brep')))
        parts = {str(i):s for i,s in enumerate(obj.Solids()) if s.Faces()}
    print(json.dumps(run(parts),indent=2))
