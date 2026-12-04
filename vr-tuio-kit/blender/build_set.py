"""큰 문·문틀 / 빛나는 돌 테두리 / 황금 신상·받침대
→ temple_door.glb (DoorSlab: 원점=문짝 가운데, DoorFrame: 원점=바닥 가운데)
→ temple_glyph.glb (GlyphFrame: +x 를 바라봄, 원점=판 가운데)
→ temple_idol.glb (Pedestal, Idol, IdolEyes: 원점=바닥 가운데, 신상은 z=1.1 위)
"""
import sys, os, math, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix, Quaternion, noise
from tk_common import *

SAMPLES = int(os.environ.get("TK_SAMPLES", 24))
STONE = dict(dark=(0.13, 0.115, 0.09), light=(0.52, 0.47, 0.39), crack=0.8, dirt=0.85, edgewear=0.6, streak=0.3)
GLYPH = [".XXX.", "X...X", "X.X.X", "X...X", ".XXX.", ".....",
         "XX.XX", "X...X", ".X.X.", "X...X", "XX.XX", "....."]


def disc(g, cx, cz, y_face, r, depth, seg=48, bev=0.012, mat=0, blk=0.5, r_in=None):
    """앞(-y)으로 튀어나온 원판 또는 고리"""
    bm = bmesh.new()
    if r_in is None:
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=depth)
    else:
        # 고리: 바깥 원기둥 - 안쪽
        outer = [(math.cos(t) * r, math.sin(t) * r) for t in (i / seg * math.tau for i in range(seg))]
        inner = [(math.cos(t) * r_in, math.sin(t) * r_in) for t in (i / seg * math.tau for i in range(seg))]
        vt = [[bm.verts.new((x, y, z)) for x, y in ring] for ring, z in ((outer, depth / 2), (inner, depth / 2))]
        vb = [[bm.verts.new((x, y, -depth / 2)) for x, y in ring] for ring in (outer, inner)]
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((vt[0][i], vt[0][j], vt[1][j], vt[1][i]))
            bm.faces.new((vt[0][j], vt[0][i], vb[0][i], vb[0][j]))
            bm.faces.new((vt[1][i], vt[1][j], vb[1][j], vb[1][i]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bev:
        bm.normal_update()
        top = [e for e in bm.edges if all(v.co.z > depth / 2 - 1e-5 for v in e.verts) and len(e.link_faces) == 2
               and e.link_faces[0].normal.dot(e.link_faces[1].normal) < 0.5]
        bmesh.ops.bevel(bm, geom=top, offset=bev, offset_type="OFFSET", segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
    # 원판 축(z) → -y 방향
    bm.transform(Matrix.Translation((cx, y_face - depth / 2, cz)) @ Matrix.Rotation(math.pi / 2, 4, "X"))
    _cull_y(bm)
    g.add_bm(bm, blk=blk, mat=mat)


def _cull_y(bm):
    bm.normal_update()
    dead = [f for f in bm.faces if f.normal.y > 0.999]
    bmesh.ops.delete(bm, geom=dead, context="FACES")


def prism(g, pts2d, y_face, depth, mat=0, blk=0.5, bev=0.006):
    """앞면(-y) 다각형을 depth 만큼 돋을새김 (pts: (x,z))"""
    bm = bmesh.new()
    f = [bm.verts.new((x, y_face - depth, z)) for x, z in pts2d]
    b = [bm.verts.new((x, y_face + 0.01, z)) for x, z in pts2d]
    n = len(pts2d)
    bm.faces.new(f)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f[i], b[i], b[j], f[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(fc.normal.y for fc in bm.faces if len(fc.verts) == n) > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    if bev:
        bm.normal_update()
        fr = [e for e in bm.edges if all(abs(v.co.y - (y_face - depth)) < 1e-5 for v in e.verts)]
        bmesh.ops.bevel(bm, geom=fr, offset=bev, offset_type="OFFSET", segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
    g.add_bm(bm, blk=blk, mat=mat)


def glyph_column(g, x0, z0, rows, cell, y_face, depth=0.02):
    for c0, c1, r in cells_to_boxes(rows):
        block(g, x0 + c0 * cell, x0 + c1 * cell, y_face - depth, y_face + 0.005, z0 + r * cell, z0 + (r + 1) * cell,
              bev=0.0, cull=("+y",), rough=0.0, blk=0.5)


def meander_row(g, xa, xb, z0, z1, y_face, units, depth=0.03):
    rows = ["X" * 10, ".........."] + MEANDER + ["..........", "X" * 10]
    full = ["".join([r] * units) for r in rows]
    cell = (z1 - z0) / len(rows)
    cw = (xb - xa) / (10 * units)
    for c0, c1, r in cells_to_boxes(full):
        block(g, xa + c0 * cw, xa + c1 * cw, y_face - depth, y_face + 0.005, z0 + r * cell, z0 + (r + 1) * cell,
              bev=0.0, cull=("+y",), rough=0.0, blk=0.5)


# ------------------------------------------------------------------ 문
def make_door():
    random.seed(3)
    # 문짝 (z 0~4.5, 나중에 원점을 가운데로)
    g = Geo()
    F = -0.3                                    # 앞면 y
    block(g, -3.4, 3.4, -0.3, 0.3, 0.0, 4.5, bev=0.035, cull=("+y",), rough=0.01)
    bw, bp = 0.24, 0.05
    for x0, x1, z0, z1 in ((-3.4, 3.4, 4.26, 4.5), (-3.4, 3.4, 0.0, 0.24), (-3.4, -3.16, 0.24, 4.26), (3.16, 3.4, 0.24, 4.26)):
        block(g, x0, x1, F - bp, F + 0.01, z0, z1, bev=0.02, cull=("+y",), rough=0.006)
    F2 = F - 0.0
    cx, cz = 0.0, 2.25
    # 해 원반
    disc(g, cx, cz, F2, 1.22, 0.05, seg=64)
    disc(g, cx, cz, F2 - 0.05, 1.12, 0.03, seg=64, r_in=0.98)
    disc(g, cx, cz, F2 - 0.05, 0.86, 0.045, seg=56)
    # 햇살
    for i in range(16):
        t = i / 16 * math.tau + math.pi / 16
        big = i % 2 == 0
        r0, r1, w = 1.24, (1.95 if big else 1.6), (0.26 if big else 0.16)
        c, s = math.cos(t), math.sin(t)
        tx, tz = -s, c
        pts = [(cx + c * r0 + tx * w, cz + s * r0 + tz * w), (cx + c * r1, cz + s * r1), (cx + c * r0 - tx * w, cz + s * r0 - tz * w)]
        prism(g, pts, F2, 0.045 if big else 0.035)
    # 얼굴
    Fc = F2 - 0.095
    for sx in (-1, 1):
        disc(g, cx + sx * 0.3, cz + 0.16, Fc, 0.13, 0.035, seg=24, bev=0.01)               # 눈두덩
        disc(g, cx + sx * 0.3, cz + 0.16, Fc - 0.035, 0.06, 0.02, seg=16, bev=0.006)        # 눈동자
        prism(g, [(cx + sx * 0.12, cz + 0.36), (cx + sx * 0.5, cz + 0.33), (cx + sx * 0.48, cz + 0.4), (cx + sx * 0.13, cz + 0.42)], Fc, 0.03)
        disc(g, cx + sx * 0.6, cz - 0.05, Fc, 0.1, 0.03, seg=20, r_in=0.05)                 # 귀고리
    prism(g, [(cx - 0.08, cz + 0.02), (cx + 0.08, cz + 0.02), (cx + 0.05, cz + 0.28), (cx - 0.05, cz + 0.28)], Fc, 0.05)  # 코
    prism(g, [(cx - 0.3, cz - 0.22), (cx + 0.3, cz - 0.22), (cx + 0.24, cz - 0.12), (cx - 0.24, cz - 0.12)], Fc, 0.03)    # 입
    prism(g, [(cx - 0.08, cz - 0.22), (cx + 0.08, cz - 0.22), (cx + 0.04, cz - 0.45), (cx, cz - 0.5), (cx - 0.04, cz - 0.45)], Fc - 0.03, 0.025)  # 혀
    # 양옆 글자 기둥, 네 귀 미로 타일
    cell = 0.085
    rows = (GLYPH * 4)[:42]
    for sx in (-1, 1):
        x0 = sx * 2.55 - 2.5 * cell
        glyph_column(g, x0, 0.45, rows, cell, F, 0.025)
    for sx in (-1, 1):
        for zz in (0.5, 3.55):
            meander_row(g, sx * 1.35 - 0.45, sx * 1.35 + 0.45, zz, zz + 0.42, F, 2, 0.025)
    slab = g.obj("DoorSlab")
    for v in slab.data.vertices:
        v.co.z -= 2.25
    slab.location.z = 2.25
    slab.data.materials.append(proc_mat("P_DoorSlab", [("stone", dict(STONE, dark=(0.12, 0.1, 0.08), light=(0.5, 0.44, 0.35), crack=1.0))], bevel_r=0.01))
    r1 = finish(slab, "M_DoorSlab", 2048, SAMPLES)
    # 문틀
    g = Geo()
    for s in (-1, 1):
        x = s * 3.3
        zs = [0.0, 0.25, 1.4, 2.55, 3.7, 4.4]
        for i, (a, b) in enumerate(zip(zs, zs[1:])):
            w = 0.38 if i == 0 else 0.3
            block(g, x - w, x + w, -0.5 - (0.05 if i == 0 else 0), 0.5, a + 0.006, b - 0.006, bev=0.025, tilt=0.003, rough=0.008)
        rows2 = (GLYPH * 3)[:36]
        glyph_column(g, x - 2.5 * 0.08, 0.45, rows2, 0.08, -0.5, 0.025)
    block(g, -3.75, 3.75, -0.58, 0.5, 4.4, 4.82, bev=0.03, rough=0.008)
    block(g, -3.85, 3.85, -0.66, 0.5, 4.82, 5.0, bev=0.025, rough=0.006)
    meander_row(g, -2.6, 2.6, 4.45, 4.78, -0.58, 7, 0.03)
    disc(g, 0, 4.61, -0.6, 0.17, 0.05, seg=32)
    block(g, -3.6, 3.6, -0.5, 0.5, -0.03, 0.025, bev=0.02, cull=("-z",), rough=0.006)        # 문턱
    frame = g.obj("DoorFrame")
    frame.data.materials.append(proc_mat("P_DoorFrame", [("stone", STONE)], bevel_r=0.01))
    r2 = finish(frame, "M_DoorFrame", 2048, SAMPLES)
    return export([slab, frame], "temple_door.glb") | {"tris": [tris(slab), tris(frame)]}


# ------------------------------------------------------------------ 빛나는 돌 테두리
def make_glyph():
    random.seed(5)
    g = Geo()
    o, i, d = 0.66, 0.5, 0.14              # 바깥 반폭, 안 반폭, 깊이 (+x 로 튀어나옴)
    for (y0, y1, z0, z1) in ((-o, o, i, o), (-o, o, -o, -i), (-o, -i, -i, i), (i, o, -i, i)):
        block(g, -0.04, d, y0, y1, z0, z1, bev=0.02, cull=("-x",), rough=0.006)
    for sy in (-1, 1):
        for sz in (-1, 1):
            bm = bmesh.new()
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.06)
            bm.transform(Matrix.Translation((d, sy * 0.58, sz * 0.58)))
            g.add_bm(bm, mat=0, smooth=True)
    ob = g.obj("GlyphFrame")
    ob.data.materials.append(proc_mat("P_Glyph", [("stone", dict(STONE, light=(0.6, 0.54, 0.43)))], bevel_r=0.01))
    finish(ob, "M_Glyph", 512, SAMPLES)
    return export([ob], "temple_glyph.glb") | {"tris": tris(ob)}


# ------------------------------------------------------------------ 황금 신상
def make_idol():
    random.seed(8)
    # 받침대
    g = Geo()
    block(g, -0.68, 0.68, -0.68, 0.68, 0.0, 0.22, bev=0.03, cull=("-z",), rough=0.008)
    block(g, -0.58, 0.58, -0.58, 0.58, 0.22, 0.3, bev=0.02, rough=0.005)
    block(g, -0.5, 0.5, -0.5, 0.5, 0.3, 0.92, bev=0.025, rough=0.007)
    for rot in range(4):
        gg = Geo()
        meander_row(gg, -0.42, 0.42, 0.42, 0.8, -0.5, 2, 0.025)
        bm = bmesh.new()
        for f in gg.f:
            pass
        me = gg.obj("_tmp")
        me.data.transform(Matrix.Rotation(rot * math.pi / 2, 4, "Z"))
        bm.from_mesh(me.data)
        bpy.data.objects.remove(me)
        g.add_bm(bm, blk=0.5)
    block(g, -0.6, 0.6, -0.6, 0.6, 0.92, 1.02, bev=0.02, rough=0.005)
    block(g, -0.55, 0.55, -0.55, 0.55, 1.02, 1.1, bev=0.025, rough=0.005)
    ped = g.obj("Pedestal")
    ped.data.materials.append(proc_mat("P_Ped", [("stone", STONE)], bevel_r=0.01))
    finish(ped, "M_Pedestal", 1024, SAMPLES)

    # 신상: 서로 겹치는 입체들을 복셀로 하나로 녹여 붙인다
    sg = Geo()

    def ell(c, r, seg=24):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1.0)
        bm.transform(Matrix.Translation(c) @ Matrix.Diagonal((*r, 1)))
        sg.add_bm(bm)

    def cap(a, b, r):
        a, b = Vector(a), Vector(b)
        d = b - a
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=r, radius2=r, depth=d.length)
        bm.transform(Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4())
        sg.add_bm(bm)
        ell(a, (r, r, r), 16)
        ell(b, (r, r, r), 16)

    ell((0, 0.02, 0.12), (0.34, 0.26, 0.13))                 # 앉은 다리
    for s in (-1, 1):
        ell((s * 0.18, -0.14, 0.15), (0.12, 0.12, 0.11))       # 무릎
        ell((s * 0.1, -0.24, 0.06), (0.1, 0.07, 0.05))         # 발
        ell((s * 0.21, 0.0, 0.73), (0.05, 0.04, 0.08))         # 귀
        ell((s * 0.22, -0.02, 0.63), (0.045, 0.045, 0.045))    # 귀고리
        cap((s * 0.19, 0.0, 0.52), (s * 0.24, -0.06, 0.36), 0.065)   # 윗팔
        cap((s * 0.24, -0.06, 0.36), (s * 0.07, -0.19, 0.3), 0.055)  # 아랫팔
        ell((s * 0.06, -0.2, 0.3), (0.06, 0.06, 0.06))         # 손
    ell((0, 0.0, 0.4), (0.22, 0.17, 0.26))                   # 몸통
    ell((0, -0.06, 0.34), (0.15, 0.15, 0.15))                # 배
    ell((0, 0.0, 0.58), (0.1, 0.09, 0.08))                   # 목
    ell((0, -0.01, 0.74), (0.22, 0.19, 0.21))                # 머리
    ell((0, -0.2, 0.7), (0.04, 0.04, 0.06))                  # 코
    cap((-0.12, -0.165, 0.795), (0.12, -0.165, 0.795), 0.03)  # 눈썹
    ell((0, -0.18, 0.63), (0.08, 0.03, 0.025))               # 입술
    ell((0, 0.0, 0.92), (0.24, 0.2, 0.07))                   # 머리띠
    for k in range(7):
        t = (k - 3) * 0.33
        ell((math.sin(t) * 0.17, -math.cos(t) * 0.11, 1.0), (0.035, 0.03, 0.1), 12)   # 깃털 볏
    for k in range(11):
        t = (k - 5) * 0.27
        ell((math.sin(t) * 0.16, -math.cos(t) * 0.135, 0.53 - 0.04 * math.cos(t)), (0.03, 0.03, 0.03), 12)  # 목걸이
    idol = sg.obj("Idol")
    for mname, kw in (("REMESH", dict(mode="VOXEL", voxel_size=0.005)), ("SMOOTH", dict(factor=0.5, iterations=6)),
                      ("DECIMATE", dict(ratio=0.055))):
        m = idol.modifiers.new(mname.lower(), mname)
        for k, v in kw.items():
            setattr(m, k, v)
    dg = bpy.context.evaluated_depsgraph_get()
    me2 = bpy.data.meshes.new_from_object(idol.evaluated_get(dg))
    idol.modifiers.clear()
    old = idol.data
    idol.data = me2
    bpy.data.meshes.remove(old)
    me2.polygons.foreach_set("use_smooth", [True] * len(me2.polygons))
    for k in ("blk", "mat"):
        a = me2.attributes.new(k, "FLOAT", "FACE")
    idol.location.z = 1.1
    idol.data.materials.append(proc_mat("P_Idol", [("gold", dict(ham=60, tarnish=0.45, bump=0.2))], bevel_r=0.0))
    r = finish(idol, "M_Idol", 1024, SAMPLES)
    # 루비 눈
    g = Geo()
    for s in (-1, 1):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.038)
        bm.transform(Matrix.Translation((s * 0.085, -0.175, 0.745 + 1.1)))
        g.add_bm(bm, smooth=True)
    eyes = g.obj("IdolEyes")
    eyes.data.materials.append(plain_mat("M_Ruby", (0.5, 0.01, 0.03), 0.0, 0.08, ((0.9, 0.02, 0.05), 0.5)))
    return export([ped, idol, eyes], "temple_idol.glb") | {"tris": [tris(ped), tris(idol), tris(eyes)]}


def main():
    only = os.environ.get("TK_ONLY", "door,glyph,idol").split(",")
    out = {}
    for k, f in (("door", make_door), ("glyph", make_glyph), ("idol", make_idol)):
        if k in only:
            reset()
            out[k] = f()
    print("@@JSON@@" + json.dumps(out, default=str))


main()
