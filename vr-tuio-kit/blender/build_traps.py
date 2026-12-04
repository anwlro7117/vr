"""함정 4종 → trap_spike.glb / trap_pit.glb / trap_log.glb / trap_boulder.glb
모두 원점 = 바닥 위 함정 가운데. 블렌더 x = 게임 x(좌우), 블렌더 y = 게임 -z(앞).
환경변수 TK_ONLY=spike,pit 처럼 일부만 만들 수 있다.
"""
import sys, os, math, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix, noise
from tk_common import *

SAMPLES = int(os.environ.get("TK_SAMPLES", 24))
STONE = dict(dark=(0.15, 0.13, 0.10), light=(0.56, 0.51, 0.42), crack=0.8, dirt=0.8, edgewear=0.6, streak=0.0)


def pyramid(g, base, x, y, z0, h, w, tw=0.0, tilt=(0, 0), mat=1, collar=True):
    """네모 쇠가시"""
    bm = bmesh.new()
    hw = w / 2
    ring = []
    for k, (dx, dy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        ring.append(bm.verts.new((dx * hw, dy * hw, 0)))
    mid = [bm.verts.new((dx * hw * .55, dy * hw * .55, h * .55)) for dx, dy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    tip = bm.verts.new((0, 0, h))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((ring[i], ring[j], mid[j], mid[i]))
        bm.faces.new((mid[i], mid[j], tip))
    R = Matrix.Rotation(tilt[0], 4, "X") @ Matrix.Rotation(tilt[1], 4, "Y") @ Matrix.Rotation(tw, 4, "Z")
    for v in bm.verts:
        v.co = R @ v.co + Vector((x, y, z0))
    g.add_bm(bm, mat=mat)
    if collar:
        block(g, x - w * .72, x + w * .72, y - w * .72, y + w * .72, z0 - 0.01, z0 + 0.035, bev=0.008, seg=1, mat=mat, rough=0.002)


# ------------------------------------------------------------------ 가시 함정
def make_spike():
    random.seed(1)
    g = Geo()
    xs = [-0.9, -0.65, -0.45, -0.1, 0.1, 0.45, 0.65, 0.9]
    ys = [-0.7, -0.52, -0.32, -0.1, 0.1, 0.32, 0.52, 0.7]
    T = 0.09
    bm = bmesh.new()
    V = [[bm.verts.new((x, y, T)) for x in xs] for y in ys]
    faces = []
    for j in range(7):
        for i in range(7):
            if i % 2 == 1 and j % 2 == 1:
                continue
            faces.append(bm.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i])))
    ext = bmesh.ops.extrude_face_region(bm, geom=faces)
    nv = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    for v in nv:
        v.co.z = 0.0
    nf = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMFace)]
    bmesh.ops.delete(bm, geom=nf, context="FACES")          # 바닥면
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.link_faces[0].normal.dot(e.link_faces[1].normal) < 0.5
             and all(v.co.z > T - 1e-4 for v in e.verts)]
    bmesh.ops.bevel(bm, geom=sharp, offset=0.012, offset_type="OFFSET", segments=2, profile=0.5, affect="EDGES", clamp_overlap=True)
    rough_up(bm, 0.004, 4.0, 3.0)
    g.add_bm(bm, blk=0.5, mat=1)
    # 구멍 속 그늘 + 쇠가시
    for j, y in enumerate((-0.42, 0.0, 0.42)):
        for i, x in enumerate((-0.55, 0.0, 0.55)):
            block(g, x - .1, x + .1, y - .11, y + .11, 0.004, 0.012, bev=0, mat=2, cull=("-z",), rough=0)
            pyramid(g, None, x, y, 0.03, random.uniform(0.56, 0.62), 0.13, random.uniform(0, 1.5),
                    (random.uniform(-.06, .06), random.uniform(-.06, .06)))
    ob = g.obj("Spike")
    ob.data.materials.append(proc_mat("P_Spike", [("stone", STONE), ("iron", dict(rust=0.55)), ("flat", dict(color=(0.01, 0.008, 0.006)))],
                                      bevel_r=0.008))
    finish(ob, "M_Spike", 1024, SAMPLES)
    return export([ob], "trap_spike.glb") | {"tris": tris(ob)}


# ------------------------------------------------------------------ 구덩이
def outline(n=44, a=0.9, b=0.74, jag=0.05, seed=2.0):
    pts = []
    for i in range(n):
        t = i / n * math.tau
        c, s = math.cos(t), math.sin(t)
        r = (abs(c) ** 4 + abs(s) ** 4) ** (-1 / 4)       # 둥근 네모
        j = 1 + noise.noise(Vector((c * 2.3, s * 2.3, seed))) * jag * 2 + random.uniform(-jag, jag) * 0.5
        pts.append(Vector((c * r * a * j, s * r * b * j, 0)))
    return pts


def make_pit():
    random.seed(4)
    g = Geo()
    P = outline()
    n = len(P)
    D = 2.4
    # 벽: 여러 고리로 내려가며 울퉁불퉁
    bm = bmesh.new()
    rings = []
    for k in range(7):
        z = -0.12 - (D - 0.12) * (k / 6) ** 1.2
        sc = 1.0 - 0.06 * (k / 6)
        ring = []
        for i, p in enumerate(P):
            q = p * sc
            d = noise.noise(Vector((p.x * 3, p.y * 3, z * 2.5))) * 0.07 if 0 < k < 6 else 0.0
            nrm = Vector((p.x, p.y, 0)).normalized()
            ring.append(bm.verts.new((q.x + nrm.x * d, q.y + nrm.y * d, z)))
        rings.append(ring)
    top = [bm.verts.new((p.x, p.y, 0.012)) for p in P]
    rings.insert(0, top)
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(list(reversed(rings[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # 안쪽을 보도록
    bm.normal_update()
    c = Vector((0, 0, -1.0))
    if sum((f.calc_center_median() - c).dot(f.normal) for f in bm.faces) > 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    g.add_bm(bm, blk=0.3, mat=0)
    # 깨진 테두리 돌 조각 (8~10 조각)
    cuts = sorted(random.sample(range(n), 9))
    for ci in range(len(cuts)):
        i0, i1 = cuts[ci], cuts[(ci + 1) % len(cuts)]
        idx = list(range(i0, i1 + 1)) if i1 > i0 else list(range(i0, n)) + list(range(0, i1 + 1))
        if len(idx) < 2:
            continue
        bm = bmesh.new()
        h = random.uniform(0.025, 0.05)
        w = random.uniform(0.14, 0.26)
        inner, outer = [], []
        for t, i in enumerate(idx):
            p = P[i]
            nrm = Vector((p.x, p.y, 0)).normalized()
            gap = 0.012 if t in (0, len(idx) - 1) else 0.0
            ww = w * (0.7 + 0.3 * math.sin(t / max(1, len(idx) - 1) * math.pi)) + random.uniform(-0.02, 0.02)
            tang = Vector((-nrm.y, nrm.x, 0))
            sh = tang * (gap if t == 0 else -gap if t == len(idx) - 1 else 0)
            inner.append((p + sh, nrm))
            outer.append((p + nrm * ww + sh, nrm))
        it = [bm.verts.new((p.x, p.y, h + random.uniform(-.006, .006))) for p, _ in inner]
        ot = [bm.verts.new((p.x, p.y, h * 0.4)) for p, _ in outer]
        ib = [bm.verts.new((p.x, p.y, -0.13)) for p, _ in inner]
        ob_ = [bm.verts.new((p.x, p.y, -0.02)) for p, _ in outer]
        for k in range(len(idx) - 1):
            bm.faces.new((it[k], it[k + 1], ot[k + 1], ot[k]))       # 윗면
            bm.faces.new((ib[k], ib[k + 1], it[k + 1], it[k]))       # 안쪽 면
            bm.faces.new((ot[k], ot[k + 1], ob_[k + 1], ob_[k]))     # 바깥 면
        for (a, b, c_, d) in ((it[0], ot[0], ob_[0], ib[0]), (it[-1], ib[-1], ob_[-1], ot[-1])):
            bm.faces.new((a, b, c_, d))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        rough_up(bm, 0.008, 6.0, ci)
        g.add_bm(bm, mat=1)
    # 굴러다니는 돌 부스러기
    for k in range(9):
        t = random.uniform(0, math.tau)
        r = random.uniform(1.1, 1.35)
        x, y = math.cos(t) * r * 0.95, math.sin(t) * r * 0.8
        s = random.uniform(0.03, 0.08)
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s)
        for v in bm.verts:
            v.co = Vector((v.co.x * random.uniform(.8, 1.3), v.co.y, v.co.z * 0.6)) + Vector((x, y, s * 0.35))
        rough_up(bm, s * 0.25, 9.0, k)
        g.add_bm(bm, mat=1)
    # 바닥 쇠가시
    for k in range(14):
        x, y = random.uniform(-0.6, 0.6), random.uniform(-0.48, 0.48)
        pyramid(g, None, x, y, -D + 0.02, random.uniform(0.3, 0.45), 0.07, random.uniform(0, 2),
                (random.uniform(-.15, .15), random.uniform(-.15, .15)), mat=2, collar=False)
    ob = g.obj("Pit")
    ob.data.materials.append(proc_mat("P_Pit", [("stone", dict(STONE, dark=(0.1, 0.085, 0.07), light=(0.38, 0.33, 0.27), crack=0.9)),
                                                ("stone", dict(STONE, scale=1.4)),
                                                ("iron", dict(rust=0.9))], bevel_r=0.01, depth_fade=(-1.9, -0.1)))
    finish(ob, "M_Pit", 1024, SAMPLES)
    # 구멍 마스크 (stencil 용)
    bm = bmesh.new()
    vs = [bm.verts.new((p.x, p.y, 0.004)) for p in P]
    bm.faces.new(vs)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    mg = Geo()
    mg.add_bm(bm, mat=0)
    mk = mg.obj("PitMask")
    mk.data.materials.append(plain_mat("M_PitMask", (0, 0, 0)))
    return export([ob, mk], "trap_pit.glb") | {"tris": tris(ob)}


# ------------------------------------------------------------------ 통나무
def make_log():
    random.seed(9)
    g = Geo()
    L, R, Z = 7.0, 0.3, 0.32
    nr, nl = 28, 40
    bm = bmesh.new()
    rings = []
    for k in range(nl + 1):
        x = -L / 2 + L * k / nl
        bend = 0.035 * math.sin(x / L * math.pi + 0.4)
        ring = []
        for i in range(nr):
            t = i / nr * math.tau
            c, s = math.cos(t), math.sin(t)
            rr = R * (1 + noise.noise(Vector((x * 1.3, c * 1.5, s * 1.5))) * 0.06 + random.uniform(-.008, .008))
            rr *= 1 - 0.05 * (abs(x) / (L / 2)) ** 2
            ring.append(bm.verts.new((x, c * rr, Z + s * rr + bend)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for i in range(nr):
            j = (i + 1) % nr
            bm.faces.new((a[i], b[i], b[j], a[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ends = [[v.co.copy() for v in rings[0]], [v.co.copy() for v in rings[-1]]]
    g.add_bm(bm, mat=0, smooth=True)
    # 마구리(나이테): 껍질 두께만큼 안쪽 고리 + 살짝 오목
    for end, ring in ((-1, ends[0]), (1, ends[1])):
        bm = bmesh.new()
        outer = [bm.verts.new(v) for v in ring]
        cx = ring[0].x
        cen = Vector((cx, sum(v.y for v in ring) / nr, sum(v.z for v in ring) / nr))
        inner = [bm.verts.new(cen + (v - cen) * 0.9 + Vector((-end * 0.012, 0, 0))) for v in ring]
        mid = bm.verts.new(cen + Vector((-end * 0.02, 0, 0)))
        bf = []
        for i in range(nr):
            j = (i + 1) % nr
            bf.append(bm.faces.new((outer[i], outer[j], inner[j], inner[i])))
        ff = [bm.faces.new((inner[i], inner[(i + 1) % nr], mid)) for i in range(nr)]
        bm.normal_update()
        for f in bm.faces:
            if f.normal.x * end < 0:
                f.normal_flip()
        g2 = Geo()
        bmesh.ops.delete(bm, geom=ff, context="FACES")
        g.add_bm(bm, mat=0, smooth=False)
        bm = bmesh.new()
        inner = [bm.verts.new(cen + (v - cen) * 0.9 + Vector((-end * 0.012, 0, 0))) for v in ring]
        mid = bm.verts.new(cen + Vector((-end * 0.02, 0, 0)))
        for i in range(nr):
            f = bm.faces.new((inner[i], inner[(i + 1) % nr], mid))
        bm.normal_update()
        for f in bm.faces:
            if f.normal.x * end < 0:
                f.normal_flip()
        g.add_bm(bm, mat=1)
    # 잘린 곁가지
    for x, t in ((-1.4, 0.9), (1.9, 2.6), (0.3, 4.2)):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.085, radius2=0.06, depth=0.2)
        M = Matrix.Translation((x, math.cos(t) * (R + 0.06), Z + math.sin(t) * (R + 0.06))) @ Matrix.Rotation(t - math.pi / 2, 4, "X")
        bm.transform(M)
        g.add_bm(bm, mat=0, smooth=False)
    # 밧줄 감기
    for x in (-2.75, -2.6, 2.6, 2.75):
        prof = []
        maj, mn = R * 1.03, 0.028
        for i in range(nr):
            t = i / nr * math.tau
            for k in range(8):
                u = k / 8 * math.tau
                rr = maj + math.cos(u) * mn
                prof.append((x + math.sin(u) * mn, math.cos(t) * rr, Z + math.sin(t) * rr))
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in prof]
        for i in range(nr):
            for k in range(8):
                a = vs[i * 8 + k]
                b = vs[i * 8 + (k + 1) % 8]
                c = vs[((i + 1) % nr) * 8 + (k + 1) % 8]
                d = vs[((i + 1) % nr) * 8 + k]
                bm.faces.new((a, b, c, d))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        g.add_bm(bm, mat=2, smooth=True)
    # 양 끝 돌 받침
    for s in (-1, 1):
        x = s * 3.3
        block(g, x - .16, x + .16, -.16, .16, 0.0, 0.42, bev=0.02, cull=("-z",), mat=3, rough=0.008)
        block(g, x - .2, x + .2, -.2, .2, 0.42, 0.5, bev=0.015, mat=3, rough=0.006)
    ob = g.obj("Log")
    ob.data.materials.append(proc_mat("P_Log", [("bark", {}), ("endgrain", {}), ("rope", {}), ("stone", STONE)], bevel_r=0.01))
    finish(ob, "M_Log", 2048, SAMPLES)
    return export([ob], "trap_log.glb") | {"tris": tris(ob)}


# ------------------------------------------------------------------ 굴러오는 바위
def make_boulder():
    random.seed(12)
    g = Geo()
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=0.9)
    for v in bm.verts:
        d = v.co.normalized()
        big = noise.noise(d * 1.6 + Vector((3, 1, 2))) * 0.07
        mid = noise.fractal(d * 4.0, 0.6, 2.0, 4) * 0.025
        cell = noise.cell(d * 3.0) * 0.03
        v.co = d * 0.9 * (1 + big + mid - cell)
    g.add_bm(bm, mat=0, smooth=True)
    ob = g.obj("Boulder")
    ob.data.materials.append(proc_mat("P_Boulder", [("stone", dict(dark=(0.09, 0.085, 0.08), light=(0.42, 0.39, 0.35), scale=1.8,
                                                                    crack=1.0, crackw=1.5, moss=0.45, moss_h=10.0, dirt=0.7, edgewear=0.3))],
                                      bevel_r=0.0))
    finish(ob, "M_Boulder", 1024, SAMPLES)
    return export([ob], "trap_boulder.glb") | {"tris": tris(ob)}


def main():
    only = os.environ.get("TK_ONLY", "spike,pit,log,boulder").split(",")
    out = {}
    for k, f in (("spike", make_spike), ("pit", make_pit), ("log", make_log), ("boulder", make_boulder)):
        if k in only:
            reset()
            out[k] = f()
    print("@@JSON@@" + json.dumps(out, default=str))


main()
