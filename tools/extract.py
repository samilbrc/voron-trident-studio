"""STEP -> pickle: unique tessellated solids + placed instances with names/colours."""
import sys, pickle, time
import numpy as np
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TDocStd import TDocStd_Document
from OCP.TCollection import TCollection_ExtendedString
from OCP.XCAFDoc import XCAFDoc_DocumentTool, XCAFDoc_ShapeTool, XCAFDoc_ColorType
from OCP.TDF import TDF_LabelSequence, TDF_Label
from OCP.TDataStd import TDataStd_Name
from OCP.Quantity import Quantity_Color, Quantity_TOC_sRGB
from OCP.TopLoc import TopLoc_Location
from OCP.TopExp import TopExp_Explorer
from OCP.TopAbs import TopAbs_SOLID, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopoDS import TopoDS
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.IFSelect import IFSelect_RetDone

src, dst, lin, ang = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
t = time.time()
doc = TDocStd_Document(TCollection_ExtendedString("x"))
r = STEPCAFControl_Reader()
r.SetNameMode(True); r.SetColorMode(True)
assert r.ReadFile(src) == IFSelect_RetDone
assert r.Transfer(doc)
print("read", round(time.time() - t), "s", flush=True)
ST = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
CT = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())

KEEP = []
def name(l):
    if l.IsNull() or not l.IsAttribute(TDataStd_Name.GetID_s()): return ""
    a = TDataStd_Name(); KEEP.append(a)
    return a.Get().ToExtString() if l.FindAttribute(TDataStd_Name.GetID_s(), a) else ""

def color(x):
    c = Quantity_Color()
    for k in (XCAFDoc_ColorType.XCAFDoc_ColorSurf, XCAFDoc_ColorType.XCAFDoc_ColorGen):
        try:
            ok = CT.GetColor(x, k, c)
        except TypeError:
            ok = CT.GetColor_s(x, k, c)
        if ok:
            v = c.Values(Quantity_TOC_sRGB)
            return tuple(round(q, 3) for q in v)
    return None

def mat(loc):
    T = loc.Transformation()
    m = np.eye(4)
    for i in range(3):
        for j in range(4):
            m[i, j] = T.Value(i + 1, j + 1)
    return m

def mesh(s):
    BRepMesh_IncrementalMesh(s, lin, False, ang, True)
    V, F, n = [], [], 0
    e = TopExp_Explorer(s, TopAbs_FACE)
    while e.More():
        f = TopoDS.Face_s(e.Current()); L = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f, L)
        if tri is not None:
            M = mat(L)
            p = np.array([[q.X(), q.Y(), q.Z()] for q in (tri.Node(i) for i in range(1, tri.NbNodes() + 1))])
            p = p @ M[:3, :3].T + M[:3, 3]
            g = np.array([tri.Triangle(i).Get() for i in range(1, tri.NbTriangles() + 1)]) - 1
            if f.Orientation() == TopAbs_REVERSED:
                g = g[:, ::-1]
            V.append(p); F.append(g + n); n += len(p)
        e.Next()
    return (np.vstack(V).astype("f4"), np.vstack(F).astype("i4")) if V else None

protos, inst = {}, []

def proto(l):
    """solids of a simple shape label -> list of dicts"""
    key = l.EntryDumpToString() if hasattr(l, "EntryDumpToString") else str(l.Tag()) + "/" + str(l.Father().Tag())
    if key in protos:
        return key
    s = ST.GetShape_s(l)
    base = color(l) or color(s)
    subs = TDF_LabelSequence(); ST.GetSubShapes_s(l, subs)
    subn = [(ST.GetShape_s(subs.Value(i)), name(subs.Value(i)), color(subs.Value(i))) for i in range(1, subs.Length() + 1)]
    out = []
    e = TopExp_Explorer(s, TopAbs_SOLID)
    while e.More():
        so = e.Current(); nm, co = "", None
        for sh, n_, c_ in subn:
            if sh.IsSame(so):
                nm, co = n_, c_
        co = co or color(so)
        if co is None:  # face colours: majority
            cnt = {}
            fe = TopExp_Explorer(so, TopAbs_FACE)
            while fe.More():
                c = color(fe.Current())
                if c: cnt[c] = cnt.get(c, 0) + 1
                fe.Next()
            co = max(cnt, key=cnt.get) if cnt else base
        g = GProp_GProps(); BRepGProp.VolumeProperties_s(so, g); c = g.CentreOfMass()
        m = mesh(so)
        if m: out.append(dict(name=nm, color=co, vol=g.Mass(), com=(c.X(), c.Y(), c.Z()), v=m[0], f=m[1]))
        e.Next()
    protos[key] = out
    return key

def walk(l, M, path, col):
    if ST.IsAssembly_s(l):
        cs = TDF_LabelSequence(); ST.GetComponents_s(l, cs)
        for i in range(1, cs.Length() + 1):
            c = cs.Value(i); ref = TDF_Label(); ST.GetReferredShape_s(c, ref)
            walk(ref, M @ mat(ST.GetLocation_s(c)), path + [name(c) + "|" + name(ref)], color(c) or col)
    else:
        inst.append(dict(path=path, M=M, proto=proto(l), color=col))

roots = TDF_LabelSequence(); ST.GetFreeShapes(roots)
for i in range(1, roots.Length() + 1):
    walk(roots.Value(i), np.eye(4), [name(roots.Value(i))], None)
pickle.dump(dict(protos=protos, inst=inst), open(dst, "wb"))
ns = sum(len(protos[i["proto"]]) for i in inst)
nt = sum(len(s["f"]) for i in inst for s in protos[i["proto"]])
print("protos", len(protos), "inst", len(inst), "solids", ns, "tris", nt, round(time.time() - t), "s")
