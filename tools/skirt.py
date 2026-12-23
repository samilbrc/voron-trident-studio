"""Official Voron Trident 250 skirt -> placed parts for the 410x410 mm frame.
The display, the power inlet and the keystone panel come from the Trident assembly, see pack.py.

usage: python skirt.py <folder with the Trident skirt STLs> <work folder>   (writes skirt.pkl)

Local axes of a side: u to the viewer's right, v up (0 = underside of the frame), w outwards (0 = face of the frame).
Straight panels are cut into start / one 25 mm honeycomb pitch / end, so the page can repeat the pitch for other frame sizes.
"""
import os, pickle, sys
import numpy as np
from manifold3d import CrossSection as CS, Manifold as Mf, Mesh

SRC, WORK = sys.argv[1:3]
SIDES = {"ön": (1, 0, 0), "arka": (-1, 0, 0), "yan, sol": (0, 0, 1), "yan, sağ": (0, 0, -1)}
PITCH, GAP = 25, 0.5
parts, panels = [], []


def stl(name):
    b = open(os.path.join(SRC, name + ".stl"), "rb").read()
    n = int.from_bytes(b[80:84], "little")
    t = np.frombuffer(b, np.dtype([("n", "<3f4"), ("v", "<9f4"), ("a", "<u2")]), n, 84)["v"].reshape(-1, 3).astype(float)
    return t - t.min(0)


def solid(t):
    u, i = np.unique(np.round(t, 4), axis=0, return_inverse=True)
    f = i.reshape(-1, 3)
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    m = Mesh(u.astype("f4"), f.astype("u4"))
    m.merge()
    m = Mf(m)
    assert m.volume() > 0
    return m.simplify(0.02)


def tris(m):
    k = m.to_mesh()
    return np.asarray(k.vert_properties)[:, :3].astype(float)[np.asarray(k.tri_verts)].reshape(-1, 3)


def world(p, side):
    n = np.array(SIDES[side], float)
    r = np.cross(-n, [0, 1, 0])
    return np.array([150, -20, 230.0]) + n * 205 - r * 205 + p[:, :1] * r + p[:, 1:2] * np.array([0, 1, 0.0]) + p[:, 2:] * n


def put(role, name, side, end, src, f=None):
    """end: which end of the side the part follows when the frame grows (-1 left, 0 middle, 1 right)"""
    p = tris(solid(stl(src)) if isinstance(src, str) else src)
    if f:
        p = np.stack(f(*p.T), 1)
    parts.append(dict(role=role, name=name, side=SIDES[side], end=end, v=world(p, side)))


def panel(names, src, body, length, cut, f, grow=0.5):
    """f maps STL axes to (t, v, w); t = distance from the end of the side that carries the corner. grow: share of the frame growth it takes"""
    p = np.stack(f(*tris(solid(stl(src))).T), 1)
    mirrored = np.linalg.det(np.stack([np.subtract(f(*e), f(0, 0, 0)) for e in np.eye(3)], 1)) < 0
    m = solid(p.reshape(-1, 3, 3)[:, ::-1].reshape(-1, 3) if mirrored else p)
    a, b = cut, cut + PITCH
    seg = []
    for lo, hi in ((None, a), (a, b), (b, None)):
        q = m
        if lo is not None: q = q.trim_by_plane((1, 0, 0), lo)
        if hi is not None: q = q.trim_by_plane((-1, 0, 0), -hi)
        q = tris(q).reshape(-1, 3, 3)
        flat = np.any([np.all(np.abs(q[:, :, 0] - x) < 1e-3, 1) for x in (a, b)], 0)  # caps left by the cut
        seg.append(q[~flat].reshape(-1, 3))
    panels.append(dict(names=names, body=body, length=length, grow=grow, seg=seg))


lg = stl("[a]_skirt_logo_x2")
hi = lg[lg[:, 2] > 8.7]
lc = (hi[:, :2].min(0) + hi[:, :2].max(0)) / 2
for s in ("ön", "arka"):
    put("primary", f"Etek köşesi {s}, sol", s, -1, "skirt_corner_b_x2", lambda x, y, z: (z, 1 - x, -y))
    put("primary", f"Etek köşesi {s}, sağ", s, 1, "skirt_corner_a_x2", lambda x, y, z: (410 - z, x - 66, -y))
    put("accent", f"Etek logosu {s}, sol", s, -1, "[a]_skirt_logo_x2", lambda x, y, z: (x - lc[0] + 45.95, y - lc[1] - 24.9, z - 21.8))
    put("accent", f"Etek logosu {s}, sağ", s, 1, "[a]_skirt_logo_x2", lambda x, y, z: (x - lc[0] + 364.05, y - lc[1] - 24.9, z - 21.8))
    put("accent", f"Ayak {s}, sol", s, -1, "[a]_skirt_corner_b_x2", lambda x, y, z: (x, -66 - z, y - 46))
    put("accent", f"Ayak {s}, sağ", s, 1, "[a]_skirt_corner_a_x2", lambda x, y, z: (366 + x, -66 - z, y - 46))
    for e, u in ((-1, 24), (1, 386)):  # plain rubber foot, not a Voron part
        put("black", f"Lastik ayak {s}, {'sol' if e < 0 else 'sağ'}", s, e, Mf.cylinder(16, 17, 15.5, 64).rotate((90, 0, 0)).translate((u, -66, -26)))


def fan():  # plain 60x20 fan, not a Voron part
    m = (CS.square((56, 56), True).offset(2, quality=48) - CS.circle(28.3, 72)).extrude(20).translate((0, 0, -20)) + CS.circle(12, 72).extrude(17).translate((0, 0, -18))
    for i in range(7):
        m += CS([[(11, -.8), (27.3, -.8), (27.3, .8), (11, .8)]]).extrude(14, 12, 38).rotate((0, 0, 360 * i / 7)).translate((0, 0, -17))
    for a in (45, 165, 285):
        m += CS([[(10, -2), (30, -2), (30, 2), (10, 2)]]).rotate(a).extrude(1.5).translate((0, 0, -20))
    return m


for s in ("yan, sol", "yan, sağ"):
    put("primary", f"Fan taşıyıcı {s}", s, 0, "side_fan_support_x2", lambda x, y, z: (y + 114.99, 1 - x, z - 20))
    for g, u, w in (("[a]_fan_grill_a_x2", 145, 1), ("[a]_fan_grill_b_x2", 265, 2)):
        put("accent", f"Fan ızgarası {s}, {w}", s, 0, g, lambda x, y, z: (x - 30 + u, y - 61, z + 1))
        if s == "yan, sol": continue  # the Trident has fans on the right only
        put("black", f"60 mm fan {s}, {w}", s, 0, fan().translate((u, -31, 1)))
        scr = Mf()
        for a in (-25, 25):
            for b in (-25, 25):
                scr += (CS.circle(2.7, 32) - CS.circle(1.2, 6)).extrude(1.6).translate((u + a, b - 31, 4.2))
        put("screw", "", s, 0, scr)

F, B = 44 + GAP, 46 + GAP
panel([("ön", -1, "Etek ön, sol")], "front_skirt_left_250", F, 101.5, F + 27.5, lambda x, y, z: (x - 12.5 + F, y - 66, z - 20))
panel([("ön", 1, "Etek ön, sağ")], "front_skirt_right_250", F, 101.5, F + 27.5, lambda x, y, z: (F + 101.5 - x, y - 66, z - 20))
panel([("yan, sol", -1, "Etek yan, sol 1"), ("yan, sağ", -1, "Etek yan, sağ 1")], "side_skirt_a_250_x2", B, 70, B + 27.5, lambda x, y, z: (y - 12.5 + B, 0.8 - x, z - 20))
panel([("yan, sol", 1, "Etek yan, sol 2"), ("yan, sağ", 1, "Etek yan, sağ 2")], "side_skirt_b_250_x2", B, 70, B + 27.5, lambda x, y, z: (y - 12.5 + B, x - 66, z - 20))
panel([("arka", -1, "Etek arka, orta")], "rear_skirt_center_250", 146.5, 117, 192.5, lambda x, y, z: (263.5 - x, 0.8 - y, z - 20), 1)
for p in panels:
    p["names"] = [dict(side=SIDES[s], end=e, name=n) for s, e, n in p["names"]]
    print(p["names"][0]["name"], [len(s) // 3 for s in p["seg"]])
pickle.dump(dict(parts=parts, panels=panels), open(os.path.join(WORK, "skirt.pkl"), "wb"))
print(len(parts), "parts")