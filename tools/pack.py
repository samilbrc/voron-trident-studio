"""Work folder (tri, ab, sb, skirt .pkl) -> data/model.json + data/model.bin.gz

usage: python pack.py <work folder> <data folder>

Every part gets a rule that says how it follows the frame. Model axes: x = depth (355 = front), y = height, z = width (left = +).
rule = {"x"|"y"|"z": one share, [share at the low end, share at the high end, low, high] or [[place, share], ...], "b": 1 | 2}
A share multiplies the growth of the frame in that axis: -0.5 / 0.5 sit at the two sides, 0 stays in the middle, for y 0 = floor, 1 = top.
Two different shares stretch the part between low and high. b: follows the lower edge of a 2040 base (1 whole part, 2 its low end).
"""
import collections, gzip, json, os, pickle, re, sys
import fast_simplification as fs
import numpy as np

WORK, OUT = sys.argv[1:3]
load = lambda n: pickle.load(open(os.path.join(WORK, n), "rb"))
A = lambda rows: np.array(rows, float)
TRI = A([[0, -1, 0, 345], [0, 0, 1, 500], [-1, 0, 0, 35], [0, 0, 0, 1]])
# toolheads: screw pattern of the X carriage and the nozzle of the Stealthburner in the Trident assembly
AB = A([[1, 0, 0, 186.1], [0, 0, 1, 260.09], [0, -1, 0, 230], [0, 0, 0, 1]])
SB = A([[0, -1, 0, 186.1], [0, 0, 1, 289.09], [-1, 0, 0, 230], [0, 0, 0, 1]])
PAINT = ("primary", "accent", "black")
W2 = [-0.5, 0.5]
# options that exist twice in the assembly, and parts that are drawn from other sources
SKIP = re.compile(r"^Tools|Toolhead_Assembly|ADXL|TL_Q5MC2|2[Hh]ole|\[a\]_xy_right$|_y_endstop_pod|Y_Endstop/|Adam's Tech|Foam Tape|PTFE_Tube"
                  r"|^Skirt/(?!.*(Mini12864|Filtered|Keystone))|Heat Set|T-[Nn]ut|Square Washer|VHB")
PRINTED_NOT = re.compile(r"10x11|Chain Wire|NEMA|Motor_Body|3-1609115|800[89]|Switch|CONN|GX-H15A|Mini12864 (Screen|Assembly/SOLID)|_Belt|Deck_Panel|Rear Panel/SOLID|Bottom Panel/Panel|MGN")

TR = {
    "LCD Case Front": "Ekran kutusu, ön",
    "Mini12864 Screen": "Ekran",
    "Jog": "Ekran düğmesi",
    "Cable Frame Anchor": "Kablo tutucu",
    "Spool Holder": "Makara tutucu",
    "NEMA17 Short": "Ekstrüder motoru",
    "NEMA17 Midsize": "Ekstrüder motoru",
    "Extruder Body": "Ekstrüder gövdesi",
    "Extruder Motor Plate": "Ekstrüder motor plakası",
    "Hotend Fan Mount": "Hotend fan yuvası",
    "Blower Housing Rear": "Üfleyici gövdesi, arka",
    "Blower Housing Front": "Üfleyici gövdesi, ön",
    "E3D V6 Body Front": "V6 gövdesi, ön",
    "E3D V6 Body Rear": "V6 gövdesi, arka",
    "Connector Cover": "Konnektör kapağı",
    "Latch": "Mandal",
    "Latch Shuttle": "Mandal sürgüsü",
    "Shuttle": "Mandal sürgüsü",
    "Guidler": "Baskı kolu",
    "Guilder A": "Baskı kolu A",
    "Guilder B": "Baskı kolu B",
    "Stealthburner Body": "Stealthburner gövdesi",
    "PCB Spacer": "Kart ara parçası",
    "4010 Axial Fan": "40 mm fan",
    "turbine": "Üfleyici çarkı",
    "bottom": "Üfleyici fan",
    "Cable Cover": "Kablo kapağı",
    "LDO-36STH20": "Ekstrüder motoru",
    "LED Diffuser Mask": "LED maskesi",
    "rgbw led pcb": "LED kartı",
    "MR825 Ballbearing 5x8x2": "Rulman",
    "Toolhead Revo Voron Front": "Revo gövdesi, ön",
    "Toolhead Revo Voron Rear": "Revo gövdesi, arka",
    "V7 wo fanV7 Fitment CAD wo fan 1.3": "Hotend soğutucu",
    "M3 Thumb Screw": "Baskı vidası",
    "40x40x10 DC Fan": "40 mm fan",
    "4020 Blower Fan": "Üfleyici fan",
    "10x11 Chain Link": "Kablo zinciri",
    "3x WAGO 221-415 mount": "Klemens yuvası",
    "wago 221-412 mount": "Klemens yuvası, küçük",
    "8008:5430": "Elektrik anahtarı",
    "c-3-1609115-3-a": "Elektrik girişi",
    "A Belt": "A kayışı",
    "B Belt": "B kayışı",
    "A Stepper Upper": "A motor yuvası, üst",
    "a stepper lower": "A motor yuvası, alt",
    "B Stepper Upper": "B motor yuvası, üst",
    "b stepper lower": "B motor yuvası, alt",
    "BTT Knob Light Shield": "Ekran düğmesi ışık halkası",
    "Chain Anchor 3 Hole V2 Trident": "Zincir bağlantısı",
    "X Chain Anchor - 3hole": "Zincir bağlantısı",
    "Corner Clip 6mm": "Panel köşe klipsi",
    "Midspan Clip 6mm": "Panel ara klipsi",
    "DIN Center Support": "DIN ray orta desteği",
    "DIN Clip": "DIN ray klipsi",
    "DIN Mount": "DIN ray yuvası",
    "Deck Panel": "Ara taban paneli",
    "Deck Support": "Ara taban desteği",
    "Deck Wire Cover Left": "Kablo kapağı, sol",
    "Deck Wire Cover Right": "Kablo kapağı, sağ",
    "Door Handle A": "Kapı kolu A",
    "Door Handle B": "Kapı kolu B",
    "Door Hinge X6": "Kapı menteşesi",
    "Door Latch Bottom": "Kapı mandalı, alt",
    "Door Latch Top": "Kapı mandalı, üst",
    "Exhaust Grill": "Egzoz ızgarası",
    "ExhaustCover": "Egzoz kapağı",
    "Filament Inlet": "Filament girişi",
    "Keystone Insert": "Keystone yuvası",
    "Kill Button": "Ekran durdurma düğmesi",
    "LCD Case Hinge": "Ekran menteşesi",
    "LCD Case Rear": "Ekran kutusu, arka",
    "mini12864 case front insert": "Ekran çerçevesi",
    "Mini12864 Assembly": "Ekran",
    "LRS PSU Bracket": "Güç kaynağı braketi",
    "RS-25 PSU Bracket": "5 V güç kaynağı braketi",
    "PSU Stabilizer": "Güç kaynağı desteği",
    "MGN9H - Carriage end": "Ray arabası ucu",
    "PRODUCT NAME 2": "Ray arabası ucu",
    "PRODUCT NAME 3": "Ray arabası ucu",
    "Magnet Sheet": "Mıknatıs",
    "Motor Body": "Z motoru",
    "NEMA17 Motor 17HS19-2004S": "NEMA17 motor",
    "Octopus Bracket": "Anakart braketi",
    "PTFE Holder": "Boru tutucu",
    "Panel": "Alt panel",
    "Rear Panel": "Arka panel",
    "Raspberry Bracket": "Raspberry Pi braketi",
    "Rear VertExt Upper Brace Left": "Arka dikme desteği, sol",
    "Rear VertExt Upper Brace Right": "Arka dikme desteği, sağ",
    "Spool Holder Base": "Makara tutucu tabanı",
    "Switch Body": "Mikro anahtar",
    "bottom panel clip": "Alt panel klipsi",
    "bottom panel hinge": "Alt panel menteşesi",
    "cable bridge 3hole": "Kablo köprüsü",
    "circlip": "Rulman segmanı",
    "circlip x2": "Rulman segmanı",
    "cover bearing": "Motor kapağı, rulmanlı",
    "cover logo": "Motor kapağı, logolu",
    "d2f cover": "Mikro anahtar kapağı",
    "idler carrier a": "Avara taşıyıcı A",
    "idler carrier b": "Avara taşıyıcı B",
    "idler front": "Avara ön kapağı",
    "idler housing": "Avara gövdesi",
    "rear skirt keystone": "Etek arka, keystone",
    "rear skirt power filtered": "Etek arka, elektrik girişi",
    "xy left": "XY bağlantısı kapağı, sol",
    "xy left lower": "XY bağlantısı, sol alt",
    "xy left upper": "XY bağlantısı, sol üst",
    "xy right D2F": "XY bağlantısı kapağı, sağ",
    "xy right lower": "XY bağlantısı, sağ alt",
    "xy right upper": "XY bağlantısı, sağ üst",
    "y Bumper": "Y tamponu",
    "z bed left": "Tabla bağlantısı, sol",
    "z bed rear": "Tabla bağlantısı, arka",
    "z bed right": "Tabla bağlantısı, sağ",
    "z carriage left": "Z arabası, sol",
    "z carriage rear": "Z arabası, arka",
    "z carriage right": "Z arabası, sağ",
    "z chain lower 3hole": "Z zinciri yuvası",
    "z rear insert 3hole": "Z zinciri bağlantısı",
    "z cover left": "Z motor kapağı, sol",
    "z cover rear": "Z motor kapağı, arka",
    "z cover right": "Z motor kapağı, sağ",
    "z endstop": "Z anahtarı yuvası",
    "z rail stop": "Z ray durdurucu",
    "z stepper left": "Z motor yuvası, sol",
    "z stepper rear": "Z motor yuvası, arka",
    "z stepper right": "Z motor yuvası, sağ",
    "SOLID": "Konnektör",
}

TR_SRC = {"sb": {"Motor Plate": "Ekstrüder motor plakası", "Main Body": "Ekstrüder gövdesi"}}


def group(src, p):
    """mesh group of a part, None = left out"""
    if src == "tri":
        if SKIP.search(p): return None
        if "Mini12864" in p: return "lcd"
        if p.startswith("Skirt") or "Bottom Panel" in p: return "skirt"
        return "enc" if re.search(r"Rear Panel|Transparent Panels|Door Latch", p) else "base"
    if src == "ab":
        if p.startswith("Bowden"): return None
        if p.startswith("Chain Anchors"): return "abch" if re.search(r"V2\.4.*3hole", p) else None
        return "abcw" if re.search(r"^(Clockwork|Connector)", p) else "ab"
    if src == "sb": return "sbcw" if p.startswith("CW2") else "revo" if re.search(r"P6 Assembly|M3x8|PTFE", p) else "sb"


def material(src, p, c):
    r = tuple(round(x * 255) for x in c) if c else (160,) * 3
    if re.search(r"Threaded Insert|Heatset|Needle_Bear|Needlebear", p): return None
    if src == "tri":
        if "Transparent Panels" in p and r == (246, 246, 243): return "glass"
        if "[a]" in p.split("/")[-1] or re.search(r"Exhaust Grill|Case Hinge|Knob", p): return "accent"
        if "HFSB" in p: return "profile"
        if r in ((15, 102, 15), (68, 150, 72)): return "black" if "MGN" in p else "pcb"
        if "Raspberry Pi" in p: return "pcb"
        if "_Belt" in p: return "black"
        if "Flex Sheet" in p: return "pei"
        if max(r) <= 75: return "black" if PRINTED_NOT.search(p) or max(r) == 75 else "primary"
        if re.search(r"60mm|6020", p): return "black"
    if src == "ab":
        if re.search(r"^Toolheads/(E3D Revo|Mosquito|Dragon|Rapido)|Connector Covers/V1.8", p): return None
        if re.search(r"SOLID|Body (Front|Rear)|Bowden Adapter (Front \(1\)$|Rear)|TL Collet|Blower Housing|Latch|Connector Covers/V2|Fan Mount", p) and not re.search(r"SHCS|DC Fan", p):
            return "accent" if r[0] > 190 else "primary"
    if src == "sb":
        if re.search(r"^(ADXL|X_Carriage)|Anchor_2|Switchwire|Cable_Cover_For_PCB", p): return None
        if re.search(r"_Printed/|Toolhead Revo Voron", p): return "accent" if r[0] > 190 else "primary"
        if "LED" in p: return "white" if r[0] > 200 else "black"
        if "Heatsink" in p: return "red"
    if re.search(r"SHCS|BHCS|FHCS|4762|Self ?[Tt]apping|DIN 913|Locknut", p): return "screw"
    if re.search(r"[Ss]haft|F695|MR8|Leadscrew$", p) and r[0] > 120: return "chrome"
    if re.search(r"PTFE|PFTE|Bowden Tube|Filament/", p): return "white"
    if r[0] > 180 and r[2] < 140 and r[1] > 130: return "brass"
    if r[0] > 170 and r[1] < 100: return "red"
    if r[2] > r[0] + 40: return "blue"
    if max(r) < 100: return "black"
    return "alu" if min(r) > 200 else "steel"


def nice(p):
    c = [x for x in p.split("/") if not re.fullmatch(r"SOLID|COMPOUND|Body\d*", x)]
    x = re.sub(r"\(.*?\)|\bv\d+(\.\d+)?\b|^\[a\]|_x\d$|_250", "", c[-1] if c else p).replace("_", " ")
    if "Connector Covers" in p: x = "Connector Cover"
    return re.sub(r"\s+", " ", x).strip(" -")


def chain(p, c):
    """a link keeps its shape and moves by its place between the two ends of the chain and the bend"""
    mix = lambda v, a, b, qa, qb: round(float(np.interp(v, sorted((a, b)), (qa, qb) if a < b else (qb, qa))), 2)
    if "Chain X" in p: return {"y": 1, "z": mix(c[2], 112, 340, -0.5, 0.25) if c[1] < 375 else mix(c[2], 235, 340, 0, 0.25)}
    if "Chain Y" in p: return {"y": 1, "z": -0.5, "x": mix(c[0], 30, 240, -0.3, 0.25) if c[1] < 375 else mix(c[0], 138, 240, 0, 0.25)}
    return {"x": -0.5, "y": mix(c[1], 25, 290, 0, 1)}


def rule(p, name, lo, hi):
    """rule of a Trident part from its name and place"""
    c, s = (lo + hi) / 2, hi - lo
    if re.search(r"Chain Link|(Unf|F)ixed End|Chain Wire Anchor", p): return chain(p, c)
    if "_Belt" in p:  # stretched between the drives, the XY joints, the carriage and the idlers
        return {"x": [[5, -0.5], [123, 0], [175, 0], [300, 0.5]], "y": 1, "z": [[100, -0.5], [208, 0], [252, 0], [360, 0.5]]}
    q, long = {}, 190 if name == "Bed heater" else 230
    screw = re.search(r"SHCS|BHCS|FHCS", name)
    side = lambda v, mid, half: 0.5 if v - mid > half else -0.5 if v - mid < -half else 0
    q["x"] = W2 + [lo[0], hi[0]] if s[0] > long else side(c[0], 165, 90)
    q["z"] = W2 + [lo[2], hi[2]] if s[2] > long else side(c[2], 230, 85)
    if screw and c[1] > 320 and c[1] < 350 and min(abs(c[2] - 425), abs(c[2] - 35)) < 6 and 0 < c[0] < 300: q["x"] = round((c[0] - 149) / 300, 3)  # Y rails
    if screw and c[1] > 332 and c[1] < 348 and 135 < c[0] < 155 and 80 < c[2] < 380: q["z"] = round((c[2] - 230) / 300, 3)  # X rail
    if re.search(r"Door Panel", p): q["z"] = [0, 0.5, lo[2], hi[2]] if c[2] > 230 else [-0.5, 0, lo[2], hi[2]]
    if "LRS-200" in p: q["z"] = -0.5
    if "Z_Chain_Lower" in p: q["z"] = 0
    if s[1] > long: q["y"] = [0, 1, lo[1], hi[1]]
    elif c[1] < 23 or "Z_Chain_Lower" in p: q["y"] = 0
    elif c[1] > 240: q["y"] = 1
    else: q["y"] = round((c[1] - 5) / 300 if screw and (c[0] > 320 or 236 < c[2] < 249) and group("tri", p) == "base" else (c[1] + 20) / 500, 3)  # Z rails or frame
    if p.endswith("Rear Panel/SOLID"):  # its opening stays around the exhaust
        q["y"] = [[lo[1], 0], [390, 1]]; q["z"] = [[lo[2], -0.5], [150, 0], [310, 0], [hi[2], 0.5]]
    if s[1] > long and ("Corner Extrusions" in p or group("tri", p) == "enc"): q["b"] = 2
    elif group("tri", p) in ("skirt", "lcd", "enc") and c[1] < 23: q["b"] = 1
    if "Mini12864" in p: q["z"] = 0
    return {k: v for k, v in q.items() if v != 0}


out = collections.defaultdict(list)
simp = {}
chains = collections.defaultdict(list)


def add(src, d, M0, q0=None):
    for i in d["inst"]:
        M = M0 @ i["M"]; pth = "/".join(x.split("|")[1] for x in i["path"][1:])
        grp = group(src, pth)
        if not grp: continue
        for k, s in enumerate(d["protos"][i["proto"]]):
            m = material(src, pth, s["color"] or i["color"])
            if m is None: continue
            v, f = s["v"], s["f"]
            if len(f) > 11000 and not pth.endswith("Leadscrew") and m not in ("primary", "accent"):
                key = (src, i["proto"], k)
                if key not in simp:
                    u, inv = np.unique(np.round(v, 3), axis=0, return_inverse=True)
                    ff = inv.reshape(-1)[f]; ff = ff[(ff[:, 0] != ff[:, 1]) & (ff[:, 1] != ff[:, 2]) & (ff[:, 0] != ff[:, 2])]
                    v2, f2 = fs.simplify(u.astype("f4"), ff.astype("i4"), target_count=12000 if "_Belt" in pth else 6000)
                    simp[key] = (v2[f2].reshape(-1, 3), np.arange(len(f2) * 3).reshape(-1, 3))
                v, f = simp[key]
            v = v @ M[:3, :3].T + M[:3, 3]; n = nice(pth); lo, hi = v.min(0), v.max(0)
            if src != "tri":
                out[(grp, m)].append((v, f, TR_SRC.get(src, {}).get(n, n), q0, m)); continue
            q = rule(pth, n, lo, hi)
            if link := re.search("Chain [XYZ]", pth):
                chains[link[0]].append((v, f, n, q, m))
                if "Link" in n:  # a second link inside the first one fills the gap when a big frame pulls them apart
                    run = {"X": ("z", 0.75 / 14), "Y": ("x", -0.55 / 13), "Z": ("y", 1 / 16)}[link[0][-1]]
                    if 0 < q.get(run[0], 0) < 1 or link[0][-1] != "Z" and q.get(run[0]) != 0.25:
                        chains[link[0]].append((v, f, n, {**q, run[0]: q.get(run[0], 0) + run[1] / 2}, m))
                continue
            out[(grp, m)].append((v, f, n, q, m))
            if "Bottom Extrusions" in pth:  # second row and seam cover that turn the base into 2040
                out[("b40", m)].append((v - [0, 20, 0], f, n, q, m))
                a, b = lo.copy(), hi.copy(); a[1], b[1] = -23, -17
                out[("b40", m)].append((*box(a, b), n, q, m))


def box(a, b):
    c = np.array([[(a, b)[x >> j & 1][j] for j in range(3)] for x in range(8)])
    t = np.array([[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4], [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]])
    return c[t].reshape(-1, 3), np.arange(36).reshape(-1, 3)


add("tri", load("tri.pkl"), TRI)
for L in chains.values():  # one part to paint: only the first piece has a name
    out[("base", "black")] += [(v, f, "" if i else n, q, m) for i, (v, f, n, q, m) in enumerate(sorted(L, key=lambda x: "Link" not in x[2]))]
HEAD = {"y": 1}
for src, M0 in (("ab", AB), ("sb", SB)):
    add(src, load(src + ".pkl"), M0, HEAD)
skirt = load("skirt.pkl")
seq = lambda v: np.arange(len(v)).reshape(-1, 3)
for p in skirt["parts"]:
    n = np.array(p["side"], float); r = np.cross(-n, [0, 1, 0]) * p["end"]
    share = (n + r) / 2
    q = {k: float(share[i]) for k, i in (("x", 0), ("z", 2)) if share[i]}
    g = {"Etek logosu ön, sol": "logol", "Etek logosu ön, sağ": "logor"}.get(p["name"], "skirt")  # the display can take their place
    out[(g, p["role"])].append((p["v"], seq(p["v"]), p["name"], {**q, "b": 1}, p["role"]))

# strips that close the 6 mm slots, one on each side of every 20 x 20 profile, just below its surface
for g, to in (("base", "slot"), ("b40", "slot40")):
    for v, _, _, q, _ in out[(g, "profile")]:
        lo, hi = v.min(0), v.max(0); c, s = (lo + hi) / 2, hi - lo; a = int(s.argmax())
        if s[a] < 30 or max(abs(np.delete(s, a) - 20)) > 0.6: continue  # corner cubes, seam covers
        for i in range(3):
            if i == a: continue
            for d in (-1, 1):
                b = np.full(3, 2.9); b[a] = s[a] / 2 - 0.5; b[i] = 0.9
                m = c.copy(); m[i] += d * 8.9
                t = box(m - b, m + b)[0]
                out[(to, "slot")].append((t, np.arange(len(t)).reshape(-1, 3), "", q, "slot"))

P = {k: np.vstack([x[0] for x in L]) for k, L in out.items()}
segs = [s for p in skirt["panels"] for s in p["seg"]]
lo = np.min([p.min(0) for p in [*P.values(), *segs]], 0); hi = np.max([p.max(0) for p in [*P.values(), *segs]], 0)
sc = (hi - lo) / 65535
blob, meshes, rules = b"", [], []


def store(V, F):
    global blob
    o = len(blob)
    idx = np.diff(F.reshape(-1).astype("<i4"), prepend=0).astype("<i4")
    blob += idx.tobytes() + np.round((V - lo) / sc).astype("<u2").T.tobytes(); blob += b"\0" * (-len(blob) % 4)
    return dict(o=o, nv=len(V), ni=int(F.size))


for (g, m), L in sorted(out.items()):
    n = 0; F, ps = [], []
    for v, f, nm, q, role in L:
        q = {k: (np.round(np.array(y, float), 3).tolist() if isinstance(y, list) else float(y)) for k, y in q.items()}
        if q not in rules: rules.append(q)
        F.append(f + n); ps.append([n, len(f), rules.index(q)] + ([TR.get(nm, nm)] + ([role] if role != m else []) if m in PAINT and nm else [])); n += len(v)
    F, V = np.vstack(F), P[(g, m)]
    a, b, c = (V[F[:, i]] for i in range(3)); keep = np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-5; F = F[keep]
    t = 0
    for p in ps: k = int(keep[t:t + p[1]].sum()); t += p[1]; p[1] = k
    meshes.append(dict(g=g, m=m, **store(V, F), p=ps))
    print(g, m, len(L), "parts", len(F), "triangles")
panels = [dict(names=[[*p_["side"], p_["end"], p_["name"]] for p_ in p["names"]], body=p["body"], length=p["length"], grow=p["grow"], seg=[store(s, seq(s)) for s in p["seg"]]) for p in skirt["panels"]]
os.makedirs(OUT, exist_ok=True)
z = gzip.compress(blob, 9, mtime=0)
open(os.path.join(OUT, "model.bin.gz"), "wb").write(z)
print("no Turkish name:", sorted({p[3] for m in meshes for p in m["p"] if len(p) > 3 and p[3] not in TR.values() and not any(p[3] in t.values() for t in TR_SRC.values()) and not re.match("Etek|Ayak|Lastik|Fan |60 mm", p[3])}))
json.dump(dict(lo=lo.tolist(), sc=sc.tolist(), rules=rules, meshes=meshes, panels=panels), open(os.path.join(OUT, "model.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(len(rules), "rules", round(len(z) / 1e6, 1), "MB")
