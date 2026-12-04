"""경기장 구조물: 내야 관중석(아래층·위층·지붕)·더그아웃·외야 관중석·펜스·광고판·백스크린·전광판·조명탑·파울폴·백네트
→ ballpark/stadium.glb, 좌석 위치 ballpark/seats.json, 좌석·관중 모델 seat.glb·fan.glb

실행: blender -b --factory-startup --python-exit-code 1 -P build_stadium.py   (TK_SKIPTEX=1 이면 텍스처 굽기 생략)
"""
import bpy, bmesh, math, os, sys, json, random
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bb_common as bb  # noqa: E402
import bb_park_shape as ps  # noqa: E402
tk = bb.tk
random.seed(11)
V2 = lambda x, y: Vector((x, y))

# 관중석 단면 값
D, RISE, N_LOW, ROW0 = 1.1, 0.52, 13, 0.6
LOW_Z0 = 1.0
U_O0, U_D, U_RISE, U_N, U_Z0 = 13.9, 1.0, 0.68, 8, 10.4
B_O0, B_D, B_RISE, B_N, B_Z0 = 0.9, 1.1, 0.55, 9, 2.6
SEAT_W = 0.8


# ---------------------------------------------------------------- 반복 텍스처
def concrete(b, uv, R):
    t = bb.torus(b, uv, R, R)
    macro = bb.noise4(b, t, 0.6, 5, 0.6)
    mid = bb.noise4(b, t, 4, 5, 0.6)
    fine = bb.noise4(b, t, 70, 3, 0.6)
    pores = b.mr(bb.voro4(b, t, 60).outputs["Distance"], 0.0, 0.12, 1.0, 0.0)
    pm = b.mr(bb.noise4(b, t, 3, 3), 0.5, 0.62, 0, 1)
    stain = b.mr(bb.noise4(b, t, 1.2, 6, 0.65, dist=0.3), 0.58, 0.75, 0, 1)
    c = b.mix(b.mr(macro, 0.35, 0.65, 0, 1), (0.30, 0.295, 0.28), (0.44, 0.43, 0.41))
    c = b.mix(b.math("MULTIPLY", b.mr(mid, 0.4, 0.7, 0, 1), 0.25), c, (0.22, 0.215, 0.2))
    c = b.mix(b.math("MULTIPLY", b.mr(fine, 0.4, 0.7, 0, 1), 0.2), c, (0.5, 0.49, 0.47))
    c = b.mix(b.math("MULTIPLY", stain, 0.45), c, (0.16, 0.15, 0.13))
    c = b.mix(b.math("MULTIPLY", pores, b.math("MULTIPLY", pm, 0.8)), c, (0.1, 0.1, 0.095))
    h = b.math("SUBTRACT", b.math("ADD", b.math("MULTIPLY", mid, 0.3), b.math("MULTIPLY", fine, 0.3)), b.math("MULTIPLY", pores, b.math("MULTIPLY", pm, 0.8)))
    return dict(col=c, rough=b.mr(fine, 0.3, 0.7, 0.78, 0.95), h=h)


def padding(b, uv, R):
    sep = b.n("ShaderNodeSeparateXYZ"); b.l(uv, sep.inputs[0])
    # 1.5m 마다 세로 이음매, 1.2m 높이 위·아래 박음질
    su = b.math("ABSOLUTE", b.math("SINE", b.math("MULTIPLY", sep.outputs["X"], bb.TAU)))
    seam = b.mr(su, 0.0, 0.025, 1.0, 0.0)
    t = bb.torus(b, uv, R, R)
    wr = bb.noise4(b, bb.torus(b, uv, R * 0.5, R), 3.5, 4, 0.6)
    fine = bb.noise4(b, t, 120, 2, 0.5)
    c = b.mix(b.mr(wr, 0.35, 0.7, 0, 1), (0.008, 0.036, 0.018), (0.016, 0.062, 0.032))
    c = b.mix(b.math("MULTIPLY", seam, 0.8), c, (0.003, 0.012, 0.006))
    c = b.mix(b.math("MULTIPLY", b.mr(fine, 0.45, 0.7, 0, 1), 0.2), c, (0.03, 0.08, 0.045))
    h = b.math("SUBTRACT", b.math("MULTIPLY", wr, 0.5), b.math("MULTIPLY", seam, 0.8))
    h = b.math("ADD", h, b.math("MULTIPLY", fine, 0.08))
    return dict(col=c, rough=b.mr(wr, 0.3, 0.7, 0.55, 0.7), h=h)


# ---------------------------------------------------------------- 메시 (면마다 UV)
class MU:
    def __init__(self):
        self.v, self.f, self.uv = [], [], []

    def quad(self, pts, uvs):
        i0 = len(self.v)
        self.v += [tuple(p) for p in pts]
        self.f.append(list(range(i0, i0 + len(pts))))
        self.uv.append(list(uvs))

    def obj(self, name, mat, tile=1.0):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        uvl = me.uv_layers.new(name="UVMap")
        for poly, uvs in zip(me.polygons, self.uv):
            for li, uv in zip(poly.loop_indices, uvs):
                uvl.data[li].uv = (uv[0] / tile, uv[1] / tile)
        me.validate()
        me.update()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        if mat:
            me.materials.append(mat)
        tk.select_only([ob])
        with bpy.context.temp_override(active_object=ob, object=ob, selected_objects=[ob], selected_editable_objects=[ob]):
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.mesh.remove_doubles(threshold=0.0005)
            bpy.ops.object.mode_set(mode="OBJECT")
        return ob


MESH = {}


def mu(k):
    if k not in MESH:
        MESH[k] = MU()
    return MESH[k]


def frames(path):
    """경로 점마다 (점, 진행방향, 바깥 법선, 누적 길이)."""
    out = []
    s = 0.0
    n = len(path)
    for i in range(n):
        a = path[max(0, i - 1)]; c = path[min(n - 1, i + 1)]
        t = (c - a).normalized()
        if i:
            s += (path[i] - path[i - 1]).length
        out.append((path[i], t, V2(t.y, -t.x), s))
    return out


def sweep(path, profile, mats, s0=0.0, caps=None):
    """profile [(o, z)] 를 path 따라 쓸어 면 만들기. mats[k] = k번째 구간 재질 키(None=비움)."""
    F = frames(path)
    plen = [0.0]
    for k in range(1, len(profile)):
        plen.append(plen[-1] + math.hypot(profile[k][0] - profile[k - 1][0], profile[k][1] - profile[k - 1][1]))

    def P(fr, o, z):
        p = fr[0] + fr[2] * o
        return (p.x, p.y, z)

    for k in range(len(profile) - 1):
        m = mats[k]
        if not m:
            continue
        (o0, z0), (o1, z1) = profile[k], profile[k + 1]
        for i in range(len(F) - 1):
            a, b2 = F[i], F[i + 1]
            ua, ub = s0 + a[3], s0 + b2[3]
            mu(m).quad([P(a, o0, z0), P(b2, o0, z0), P(b2, o1, z1), P(a, o1, z1)],
                       [(ua, plen[k]), (ub, plen[k]), (ub, plen[k + 1]), (ua, plen[k + 1])])
    if caps:
        for fr in (F[0], F[-1]):
            pp = list(profile)
            if pp[-1][1] != 0:
                pp.append((pp[-1][0], 0.0))
            if pp[0][1] != 0:
                pp.append((pp[0][0], 0.0))
            pts = [P(fr, o, z) for o, z in pp]
            uvs = [(o, z) for o, z in pp]
            mu(caps).quad(pts, uvs)


def box(m, c, t, n, w, d, h, z0):
    """경로 방향 t, 바깥 법선 n 기준 상자. c=바닥 중심(2D), w=길이(t), d=깊이(n), h=높이."""
    t = t.normalized(); n = n.normalized()
    hw, hd = w / 2, d / 2
    P = lambda a, bb_, z: tuple((c + t * a + n * bb_)) + (z,)
    v = [P(-hw, -hd, z0), P(hw, -hd, z0), P(hw, hd, z0), P(-hw, hd, z0),
         P(-hw, -hd, z0 + h), P(hw, -hd, z0 + h), P(hw, hd, z0 + h), P(-hw, hd, z0 + h)]
    for f in ((0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7), (0, 3, 2, 1)):
        pts = [v[i] for i in f]
        uvs = [(p[0] + p[1], p[2]) for p in pts]
        mu(m).quad(pts, uvs)


def cyl(m, c, r0, r1, z0, z1, seg=10):
    for i in range(seg):
        a0, a1 = bb.TAU * i / seg, bb.TAU * (i + 1) / seg
        p = lambda a, r, z: (c[0] + r * math.cos(a), c[1] + r * math.sin(a), z)
        mu(m).quad([p(a0, r0, z0), p(a1, r0, z0), p(a1, r1, z1), p(a0, r1, z1)],
                   [(a0 * r0, z0), (a1 * r0, z0), (a1 * r1, z1), (a0 * r1, z1)])
    for z, r in ((z1, r1),):
        mu(m).quad([(c[0] + r * math.cos(bb.TAU * i / seg), c[1] + r * math.sin(bb.TAU * i / seg), z) for i in range(seg)],
                   [(math.cos(bb.TAU * i / seg) * r, math.sin(bb.TAU * i / seg) * r) for i in range(seg)])


def tube(m, a, b2, r, seg=6):
    """3D 두 점 사이 파이프."""
    a, b2 = Vector(a), Vector(b2)
    d = (b2 - a)
    L = d.length
    d.normalize()
    up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    x = d.cross(up).normalized(); y = d.cross(x).normalized()
    for i in range(seg):
        a0, a1 = bb.TAU * i / seg, bb.TAU * (i + 1) / seg
        o0 = x * math.cos(a0) * r + y * math.sin(a0) * r
        o1 = x * math.cos(a1) * r + y * math.sin(a1) * r
        mu(m).quad([tuple(a + o0), tuple(a + o1), tuple(b2 + o1), tuple(b2 + o0)],
                   [(a0 * r, 0), (a1 * r, 0), (a1 * r, L), (a0 * r, L)])


# ---------------------------------------------------------------- 경로
FRONT = bb.fillet_path(ps.front_raw(), ps.FILLET, 0.8)


def cum(path):
    L = [0.0]
    for i in range(1, len(path)):
        L.append(L[-1] + (path[i] - path[i - 1]).length)
    return L


LF = cum(FRONT)


def s_at_t(side, t):
    """파울라인 거리 t 에 해당하는 앞줄 경로 길이 s."""
    d = V2(side * ps.SQ, ps.SQ)
    best = None
    for i in range(len(FRONT) - 1):
        a, b2 = FRONT[i], FRONT[i + 1]
        if (a.x * side < 0) and (b2.x * side < 0):
            continue
        ta, tb = a.dot(d), b2.dot(d)
        if (ta - t) * (tb - t) <= 0 and ta != tb:
            f = (t - ta) / (tb - ta)
            s = LF[i] + f * (LF[i + 1] - LF[i])
            if best is None or abs(s - (LF[-1] / 2)) < abs(best - LF[-1] / 2) or True:
                best = s
                if side < 0:
                    return s
    return best


def sub_path(path, L, s0, s1):
    """경로 길이 s0~s1 부분."""
    out = []

    def at(s):
        for i in range(len(path) - 1):
            if L[i] <= s <= L[i + 1]:
                f = 0 if L[i + 1] == L[i] else (s - L[i]) / (L[i + 1] - L[i])
                return path[i].lerp(path[i + 1], f)
        return path[-1]
    out.append(at(s0))
    for i in range(len(path)):
        if s0 < L[i] < s1:
            out.append(path[i])
    out.append(at(s1))
    return out


def arc(R, a0, a1, step_deg=1.0):
    n = max(2, int(abs(a1 - a0) / step_deg))
    return [V2(R * math.sin(math.radians(a0 + (a1 - a0) * i / n)), R * math.cos(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# ---------------------------------------------------------------- 단면
def low_profile(first_row=0, dugout=False):
    pr, mt = [], []
    if not dugout:
        pr += [(0, 0), (0, 1.2), (0.35, 1.2), (0.35, LOW_Z0)]
        mt += ["pad", "conc", "conc"]
        pr += [(ROW0 + D, LOW_Z0)]
        mt += ["conc"]
        start = 1
    else:
        # 더그아웃: 앞턱 → 바닥 → 뒷벽 → 지붕 위 → 계단식 관중석
        pr += [(0, 0), (0, -0.8), (3.4, -0.8), (3.4, 1.65), (ROW0 + D * first_row, 1.65)]
        mt += ["conc", "conc", "conc", "conc"]
        start = first_row
        pr += [(ROW0 + D * first_row, LOW_Z0 + (first_row) * RISE)]
        mt += ["conc"]
        pr += [(ROW0 + D * (first_row + 1), LOW_Z0 + first_row * RISE)]
        mt += ["conc"]
        start = first_row + 1
    for i in range(start, N_LOW):
        z = LOW_Z0 + i * RISE
        pr += [(ROW0 + D * i, z), (ROW0 + D * (i + 1), z)]
        mt += ["conc", "conc"]
    zt = LOW_Z0 + (N_LOW - 1) * RISE
    pr += [(ROW0 + D * N_LOW + 3.0, zt), (ROW0 + D * N_LOW + 3.0, zt + 1.1), (ROW0 + D * N_LOW + 3.4, zt + 1.1),
           (ROW0 + D * N_LOW + 3.4, 0)]
    mt += ["conc", "conc", "conc", "conc"]
    return pr, mt


LOW_BACK = ROW0 + D * N_LOW          # 14.9
LOW_TOP = LOW_Z0 + (N_LOW - 1) * RISE  # 7.24


def up_profile():
    pr = [(LOW_BACK + 2.7, LOW_TOP), (LOW_BACK + 2.7, 9.0), (13.5, 9.0), (13.5, 10.6), (U_O0, 10.6), (U_O0, U_Z0)]
    mt = ["glass", "soffit", "conc", "conc", "conc"]
    pr += [(U_O0 + U_D, U_Z0)]
    mt += ["conc"]
    for j in range(1, U_N):
        z = U_Z0 + j * U_RISE
        pr += [(U_O0 + U_D * j, z), (U_O0 + U_D * (j + 1), z)]
        mt += ["conc", "conc"]
    zt = U_Z0 + (U_N - 1) * U_RISE
    e = U_O0 + U_D * U_N
    pr += [(e, zt + 1.2), (e + 0.4, zt + 1.2), (e + 0.4, 9.0)]
    mt += ["conc", "conc", "conc"]
    return pr, mt


def bleacher_profile():
    pr = [(0.6, 0), (0.6, 2.75), (B_O0, 2.75), (B_O0, B_Z0), (B_O0 + B_D, B_Z0)]
    mt = ["conc", "conc", "conc", "conc"]
    for k in range(1, B_N):
        z = B_Z0 + k * B_RISE
        pr += [(B_O0 + B_D * k, z), (B_O0 + B_D * (k + 1), z)]
        mt += ["conc", "conc"]
    e = B_O0 + B_D * B_N
    zt = B_Z0 + (B_N - 1) * B_RISE
    pr += [(e, zt + 1.2), (e + 0.4, zt + 1.2), (e + 0.4, 0)]
    mt += ["conc", "conc", "conc"]
    return pr, mt


# ---------------------------------------------------------------- 좌석 위치
SEATS = []   # (구역 이름, [x, y, z, yaw] three 좌표)


def seat_rows(path, rows, aisles_s, section, skip=None):
    """rows: [(o, z, row_index)], aisles_s: 기준 경로(FRONT 길이) 위 통로 위치들. path 는 기준 경로."""
    Lp = cum(path)
    for (o, z, ri) in rows:
        Q = bb.offset_path(path, -o)
        LQ = cum(Q)

        def mapS(s):
            for i in range(len(Lp) - 1):
                if Lp[i] <= s <= Lp[i + 1]:
                    f = 0 if Lp[i + 1] == Lp[i] else (s - Lp[i]) / (Lp[i + 1] - Lp[i])
                    return LQ[i] + f * (LQ[i + 1] - LQ[i])
            return LQ[-1]

        def at(sq):
            for i in range(len(LQ) - 1):
                if LQ[i] <= sq <= LQ[i + 1]:
                    f = 0 if LQ[i + 1] == LQ[i] else (sq - LQ[i]) / (LQ[i + 1] - LQ[i])
                    return Q[i].lerp(Q[i + 1], f), (Q[i + 1] - Q[i]).normalized()
            return Q[-1], (Q[-1] - Q[-2]).normalized()

        cuts = [0.0] + list(aisles_s) + [Lp[-1]]
        for a, b2 in zip(cuts[:-1], cuts[1:]):
            qa, qb = mapS(a) + (0.75 if a > 0 else 0.5), mapS(b2) - (0.75 if b2 < Lp[-1] else 0.5)
            n = int((qb - qa) / SEAT_W)
            if n < 1:
                continue
            step = (qb - qa) / n
            for k in range(n):
                sq = qa + step * (k + 0.5)
                sF = a + (b2 - a) * (k + 0.5) / n
                if skip and skip(sF, ri):
                    continue
                p, t = at(sq)
                f = V2(-t.y, t.x)   # 경기장 쪽
                yaw = math.atan2(f.x, -f.y)
                SEATS.append((section, [round(p.x, 3), round(z, 3), round(-p.y, 3), round(yaw, 4)]))


def aisle_steps(path, aisles_s, o0, d, rise, n, z0, rail=True):
    Lp = cum(path)
    for s in aisles_s:
        for i in range(len(Lp) - 1):
            if Lp[i] <= s <= Lp[i + 1]:
                f = (s - Lp[i]) / max(1e-6, Lp[i + 1] - Lp[i])
                c = path[i].lerp(path[i + 1], f)
                t = (path[i + 1] - path[i]).normalized()
                break
        nrm = V2(t.y, -t.x)
        pts = []
        for r in range(n):
            o = o0 + d * r
            z = z0 + r * rise
            if r:
                box("conc", c + nrm * (o + d * 0.25), t, nrm, 1.2, d * 0.5, rise * 0.5, z)
            pts.append(c + nrm * (o + d * 0.5))
        if rail:
            for r in range(n - 1):
                a = pts[r]; b2 = pts[r + 1]
                tube("rail", (a.x, a.y, z0 + r * rise + 0.95), (b2.x, b2.y, z0 + (r + 1) * rise + 0.95), 0.025)
                tube("rail", (a.x, a.y, z0 + r * rise), (a.x, a.y, z0 + r * rise + 0.95), 0.025)


# ---------------------------------------------------------------- 만들기
def build():
    L = LF[-1]
    s3 = {t: s_at_t(-1, t) for t in (3.0, 17.0, 30.0)}
    s1 = {t: s_at_t(1, t) for t in (3.0, 17.0, 30.0)}
    # 3루 끝(s=0) ... 홈 뒤 ... 1루 끝(s=L). 3루 쪽 s 는 t 가 커질수록 작아진다.
    dug = [(s3[17.0], s3[3.0]), (s1[3.0], s1[17.0])]
    up = (s3[30.0], s1[30.0])
    cuts = sorted({0.0, L, *[x for d in dug for x in d]})
    pr_n, mt_n = low_profile()
    pr_d, mt_d = low_profile(first_row=3, dugout=True)
    for a, b2 in zip(cuts[:-1], cuts[1:]):
        is_dug = any(abs(a - d0) < 1e-3 and abs(b2 - d1) < 1e-3 for d0, d1 in dug)
        sp = sub_path(FRONT, LF, a, b2)
        if is_dug:
            sweep(sp, pr_d, mt_d, s0=a, caps="conc")
        else:
            sweep(sp, pr_n, mt_n, s0=a, caps="conc")
    # 더그아웃 안: 벤치·난간·지붕 앞 패드·물통
    for d0, d1 in dug:
        sp = sub_path(FRONT, LF, d0, d1)
        sweep(sp, [(-0.15, 1.45), (3.4, 1.45)], ["conc"], s0=d0)
        sweep(sp, [(-0.15, 1.45), (-0.15, 1.68), (0.4, 1.68)], ["pad", "pad"], s0=d0)
        sweep(sp, [(2.85, -0.8), (2.85, -0.35), (3.35, -0.35)], ["wood", "wood"], s0=d0)
        sweep(sp, [(0.12, 0.85), (0.12, 1.0), (0.26, 1.0), (0.26, 0.85), (0.12, 0.85)], ["pad"] * 4, s0=d0)
        F = frames(sp)
        Ld = F[-1][3]
        for k in range(int(Ld / 2.2) + 1):
            s = min(Ld, k * 2.2 + 0.2)
            for i in range(len(F) - 1):
                if F[i][3] <= s <= F[i + 1][3]:
                    p = F[i][0].lerp(F[i + 1][0], (s - F[i][3]) / max(1e-6, F[i + 1][3] - F[i][3]))
                    nn = F[i][2]
                    q = p + nn * 0.19
                    tube("rail", (q.x, q.y, 0.0), (q.x, q.y, 0.86), 0.03)
                    break
        p = F[1][0] + F[1][2] * 2.7
        cyl("orange", (p.x, p.y), 0.28, 0.28, -0.8, -0.25, 12)
        cyl("white", (p.x, p.y), 0.29, 0.29, -0.25, -0.18, 12)
    # 위층 + 지붕 + 기둥 + 조명줄 + 띠 전광판
    sp = sub_path(FRONT, LF, *up)
    pr_u, mt_u = up_profile()
    sweep(sp, pr_u, mt_u, s0=up[0], caps="conc")
    rib = MU()
    Fr = frames(sp)
    for i in range(len(Fr) - 1):
        a, b2 = Fr[i], Fr[i + 1]
        pa_, pb_ = a[0] + a[2] * 13.45, b2[0] + b2[2] * 13.45
        rib.quad([(pa_.x, pa_.y, 9.25), (pb_.x, pb_.y, 9.25), (pb_.x, pb_.y, 10.35), (pa_.x, pa_.y, 10.35)],
                 [(a[3] / 8.8, 0), (b2[3] / 8.8, 0), (b2[3] / 8.8, 1), (a[3] / 8.8, 1)])
    e = U_O0 + U_D * U_N
    sweep(sp, [(14.6, 21.2), (e + 1.6, 20.0), (e + 1.6, 19.6), (14.6, 20.8), (14.6, 21.2)], ["roof", "roof", "roofunder", "roof"], s0=up[0])
    sweep(sp, [(14.75, 20.75), (14.75, 20.45)], ["lamp"], s0=up[0])
    F = frames(sp)
    Lu = F[-1][3]
    nc = int(Lu / 11)
    for k in range(nc + 1):
        s = Lu * k / nc
        for i in range(len(F) - 1):
            if F[i][3] <= s <= F[i + 1][3] or (k == nc and i == len(F) - 2):
                f = min(1.0, (s - F[i][3]) / max(1e-6, F[i + 1][3] - F[i][3]))
                p = F[i][0].lerp(F[i + 1][0], f)
                nn, tt = F[i][2], F[i][1]
                top_back = U_Z0 + (U_N - 1) * U_RISE + 1.2
                cb = p + nn * (e + 0.8)
                box("steel", cb, tt, nn, 0.5, 0.5, 19.7 - top_back, top_back)
                # 지붕 받치는 트러스
                tube("steel", (cb.x, cb.y, 19.6), tuple(p + nn * 15.0) + (20.7,), 0.09)
                tube("steel", (cb.x, cb.y, 17.0), tuple(p + nn * 18.0) + (20.3,), 0.07)
                break
    aisles_up = [up[0] + (up[1] - up[0]) * k / 8 for k in range(1, 8)]
    aisle_steps(sp, [s - up[0] for s in aisles_up], U_O0, U_D, U_RISE, U_N, U_Z0)
    # 내야 관중석 통로 계단
    n_ais = 16
    aisles = [L * k / n_ais for k in range(1, n_ais)]
    aisles = [a for a in aisles if not any(d0 - 0.8 < a < d1 + 0.8 for d0, d1 in dug)]
    aisle_steps(FRONT, aisles, ROW0, D, RISE, N_LOW, LOW_Z0)
    # 좌석 위치: 아래층
    def skip_low(sF, ri):
        return ri < 3 and any(d0 - 0.3 < sF < d1 + 0.3 for d0, d1 in dug)
    rows = [(ROW0 + D * i + 0.62, LOW_Z0 + i * RISE, i) for i in range(N_LOW)]
    # 구역마다 따로 (화면마다 안 보이는 구역은 그리지 않도록)
    sec_cuts = [0.0] + [L * k / 10 for k in range(1, 10)] + [L]
    for si, (a, b2) in enumerate(zip(sec_cuts[:-1], sec_cuts[1:])):
        spp = sub_path(FRONT, LF, a, b2)
        ais = [x - a for x in aisles if a < x < b2]
        seat_rows(spp, rows, ais, f"L{si}", skip=lambda sF, ri, a=a: skip_low(sF + a, ri))
    # 위층
    rows_u = [(U_O0 + U_D * j + 0.55, U_Z0 + j * U_RISE, j) for j in range(U_N)]
    ucut = [up[0] + (up[1] - up[0]) * k / 4 for k in range(5)]
    for si, (a, b2) in enumerate(zip(ucut[:-1], ucut[1:])):
        spp = sub_path(FRONT, LF, a, b2)
        seat_rows(spp, rows_u, [x - a for x in aisles_up if a < x < b2], f"U{si}")
    # 외야: 펜스·노란 선·광고판·백스크린·외야석
    fence = arc(ps.FENCE, 45, -45, 0.75)
    sweep(fence, [(0, 0), (0, 2.25), (0, 2.42), (0.42, 2.42), (0.42, 0)], ["pad", "yellow", "yellow", "conc"])
    for side in (-1, 1):
        pole = V2(*ps.pole(side))
        endF = V2(*ps.line_pt(side, ps.FENCE, ps.OFF))
        seg = [endF, pole] if side > 0 else [pole, endF]
        sweep(seg, [(0, 0), (0, 2.25), (0, 2.42), (0.42, 2.42), (0.42, 0)], ["pad", "yellow", "yellow", "conc"])
        # 파울폴 + 그물 날개
        cyl("yellow", (pole.x + side * 0.1, pole.y + 0.1), 0.16, 0.13, 0, 16.0, 12)
        o = V2(-side, 1).normalized()
        a0 = pole + o * 0.15
        a1 = pole + o * 0.75
        mu("yellow").quad([(a0.x, a0.y, 3.0), (a1.x, a1.y, 3.0), (a1.x, a1.y, 15.5), (a0.x, a0.y, 15.5)], [(0, 0), (1, 0), (1, 12), (0, 12)])
        # 외야석
        a_in, a_out = (12, 44) if side > 0 else (-12, -44)
        pa = arc(ps.FENCE + 0.42, a_out, a_in, 1.0) if side > 0 else arc(ps.FENCE + 0.42, a_in, a_out, 1.0)
        pr_b, mt_b = bleacher_profile()
        sweep(pa, pr_b, mt_b, caps="conc")
        aisles_b = [cum(pa)[-1] * k / 4 for k in range(1, 4)]
        aisle_steps(pa, aisles_b, B_O0, B_D, B_RISE, B_N, B_Z0)
        rows_b = [(B_O0 + B_D * k + 0.62, B_Z0 + k * B_RISE, k) for k in range(B_N)]
        Lb = cum(pa)[-1]
        for si in range(2):
            a, b2 = Lb * si / 2, Lb * (si + 1) / 2
            spp = sub_path(pa, cum(pa), a, b2)
            seat_rows(spp, rows_b, [x - a for x in aisles_b if a < x < b2], f"B{'R' if side > 0 else 'L'}{si}")
        # 모서리 건물 (내야석 끝 ~ 외야석 사이)
        endB = V2(*ps.line_pt(side, ps.FENCE + 2, ps.OFF + LOW_BACK + 3.4))
        ba = V2(*ps.line_pt(side, ps.FENCE + 0.5, ps.OFF + 0.6))
        r1 = math.radians(44 * side)
        bf = V2((ps.FENCE + 1.2) * math.sin(r1), (ps.FENCE + 1.2) * math.cos(r1))
        bk = V2((ps.FENCE + 12) * math.sin(r1), (ps.FENCE + 12) * math.cos(r1))
        poly = [ba, endB, bk, bf] if side > 0 else [bf, bk, endB, ba]
        poly.append(poly[0])
        sweep(poly, [(0, 0), (0, 6.5)], ["conc"])
        sweep(poly, [(0.02, 6.5), (0.02, 8.0)], ["glass"])
        sweep(poly, [(0, 8.0), (0, 9.2)], ["conc"])
        cen = sum(poly[:-1], V2(0, 0)) / 4
        mu("conc").quad([(p.x, p.y, 9.2) for p in poly[:-1]], [(p.x, p.y) for p in poly[:-1]])
    # 광고판 (게임이 글자 텍스처를 입힌다)
    ads = []
    k = 0
    for side in (-1, 1):
        for j in range(5):
            a_mid = side * (15.5 + j * 6.4)
            half = math.degrees(3.15 / ps.FENCE)
            pts = arc(ps.FENCE - 0.02, a_mid - half * side, a_mid + half * side, 0.5) if side > 0 else arc(ps.FENCE - 0.02, a_mid + half, a_mid - half, 0.5)
            if side < 0:
                pts = list(reversed(pts))
            m = MU()
            n = len(pts) - 1
            for i in range(n):
                p0, p1 = pts[i], pts[i + 1]
                m.quad([(p0.x, p0.y, 0.62), (p1.x, p1.y, 0.62), (p1.x, p1.y, 1.42), (p0.x, p0.y, 1.42)],
                       [(i / n, 0), ((i + 1) / n, 0), ((i + 1) / n, 1), (i / n, 1)])
            ads.append((f"AdPanel_{k:02d}", m))
            k += 1
    # 백스크린 (가운데 어두운 벽)
    sweep(arc(ps.FENCE + 0.42, 12, -12, 1.0), [(0.6, 0), (0.6, 9.5), (1.6, 9.5), (1.6, 0)], ["eye", "conc", "conc"], caps="conc")
    # 전광판
    by = 74.0
    box("steel", V2(0, by + 0.7), V2(1, 0), V2(0, 1), 24.0, 1.3, 10.6, 10.7)
    for x in (-8, 8):
        box("steel", V2(x, by + 1.0), V2(1, 0), V2(0, 1), 0.9, 0.9, 10.8, 0)
        box("steel", V2(x, by + 1.0), V2(1, 0), V2(0, 1), 1.6, 1.6, 0.6, 0)
    scr = MU()
    scr.quad([(-11, by - 0.01, 11.5), (11, by - 0.01, 11.5), (11, by - 0.01, 20.5), (-11, by - 0.01, 20.5)],
             [(0, 0), (1, 0), (1, 1), (0, 1)])
    # 조명탑
    for side in (-1, 1):
        for ang, R in ((25, 84), (58, 74)):
            a = math.radians(ang * side)
            base = V2(R * math.sin(a), R * math.cos(a))
            cyl("steel", (base.x, base.y), 0.75, 0.38, 0, 36.0, 10)
            cyl("conc", (base.x, base.y), 1.3, 1.3, 0, 0.8, 10)
            to_f = (V2(0, 28) - base).normalized()
            rt = V2(to_f.y, -to_f.x)
            hc = base + to_f * 0.8
            # 조명 틀 (앞으로 기울임)
            tilt = math.radians(22)
            for r in range(5):
                for c in range(7):
                    u = (c - 3) * 1.25
                    v = (r - 2) * 1.2
                    z = 38.0 + v * math.cos(tilt)
                    off = -v * math.sin(tilt)
                    p = hc + rt * u + to_f * off
                    box("steel", p, rt, to_f, 1.0, 0.45, 1.0, z - 0.5)
                    q = p + to_f * 0.24
                    mu("lamp").quad([tuple(q + rt * -0.42) + (z - 0.42,), tuple(q + rt * 0.42) + (z - 0.42,),
                                     tuple(q + rt * 0.42) + (z + 0.42,), tuple(q + rt * -0.42) + (z + 0.42,)],
                                    [(0, 0), (1, 0), (1, 1), (0, 1)])
            for z in (35.4, 40.6):
                a1 = hc + rt * -4.6; a2 = hc + rt * 4.6
                tube("steel", (a1.x, a1.y, z), (a2.x, a2.y, z), 0.12)
    # 백네트: 기둥 + 그물
    s_a, s_b = s_at_t(-1, 2.9), s_at_t(1, 2.9)
    net_path = sub_path(FRONT, LF, s_a, s_b)
    netm = MU()
    Fn = frames(net_path)
    for i in range(len(Fn) - 1):
        a, b2 = Fn[i], Fn[i + 1]
        pa_, pb_ = a[0] + a[2] * 0.08, b2[0] + b2[2] * 0.08
        netm.quad([(pa_.x, pa_.y, 1.2), (pb_.x, pb_.y, 1.2), (pb_.x, pb_.y, 8.2), (pa_.x, pa_.y, 8.2)],
                  [(a[3] / 0.6, 0), (b2[3] / 0.6, 0), (b2[3] / 0.6, 7.0 / 0.6), (a[3] / 0.6, 7.0 / 0.6)])
    Ln = Fn[-1][3]
    for k in range(6):
        s = Ln * k / 5
        for i in range(len(Fn) - 1):
            if Fn[i][3] <= s <= Fn[i + 1][3] + 1e-6:
                p = Fn[i][0].lerp(Fn[i + 1][0], min(1, (s - Fn[i][3]) / max(1e-6, Fn[i + 1][3] - Fn[i][3]))) + Fn[i][2] * 0.2
                cyl("steel", (p.x, p.y), 0.11, 0.09, 1.2, 8.4, 8)
                break
    top = [(f[0] + f[2] * 0.1) for f in Fn]
    for i in range(len(top) - 1):
        tube("steel", (top[i].x, top[i].y, 8.25), (top[i + 1].x, top[i + 1].y, 8.25), 0.03, 4)
    return ads, scr, netm, rib


# ---------------------------------------------------------------- 좌석·관중 모델
def seat_model():
    g = tk.Geo()
    # 의자 방향: -Y 가 경기장 쪽 (three +Z)
    tk.block(g, -0.24, 0.24, -0.42, -0.02, 0.40, 0.46, bev=0, rough=0, mat=0, cull=("-z",))
    tk.block(g, -0.24, 0.24, -0.02, 0.05, 0.44, 0.92, bev=0, rough=0, mat=0, cull=("-z",))
    for x in (-0.3, 0.3):
        tk.block(g, x - 0.03, x + 0.03, -0.3, 0.06, 0.0, 0.62, bev=0, rough=0, mat=1, cull=("-z",))
    ob = g.obj("Seat")
    ob.data.materials.append(tk.plain_mat("M_SeatPlastic", (0.03, 0.07, 0.25), 0, 0.42))
    ob.data.materials.append(tk.plain_mat("M_SeatFrame", (0.05, 0.05, 0.055), 0.6, 0.45))
    vals = [0.0] * len(ob.data.polygons)
    ob.data.attributes["mat"].data.foreach_get("value", vals)
    ob.data.polygons.foreach_set("material_index", [int(round(v)) for v in vals])
    return ob


def fan_model():
    """앉은 관중 (꼭짓점 색: 빨강=옷, 초록=피부, 파랑=바지·머리). 게임이 사람마다 색을 바꾼다."""
    me_list = []
    bm = bmesh.new()
    col = bm.loops.layers.color.new("Col")

    def part(geom_fn, c):
        tmp = bmesh.new()
        geom_fn(tmp)
        for f in tmp.faces:
            f.smooth = True
        me = bpy.data.meshes.new("tmp")
        tmp.to_mesh(me)
        tmp.free()
        n0 = len(bm.faces)
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        bm.faces.ensure_lookup_table()
        for f in bm.faces[n0:]:
            for l in f.loops:
                l[col] = (*c, 1.0)

    def ell(cx, cy, cz, rx, ry, rz, u=8, v=5):
        def f(t):
            bmesh.ops.create_uvsphere(t, u_segments=u, v_segments=v, radius=1.0)
            for vv in t.verts:
                vv.co = Vector((cx + vv.co.x * rx, cy + vv.co.y * ry, cz + vv.co.z * rz))
        return f

    def cap(a, b2, r0, r1, seg=5):
        def f(t):
            A, B = Vector(a), Vector(b2)
            d = (B - A)
            L = d.length
            bmesh.ops.create_cone(t, cap_ends=True, cap_tris=False, segments=seg, radius1=r0, radius2=r1, depth=L)
            q = Vector((0, 0, 1)).rotation_difference(d.normalized())
            for vv in t.verts:
                vv.co = A + d * 0.5 + q @ vv.co
        return f

    SH, SK, PA = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    # 앉은 자세: 엉덩이 높이 0.47, 앞(-Y)
    part(ell(0, 0.02, 0.86, 0.19, 0.13, 0.3, 7, 5), SH)                    # 몸통
    part(ell(0, 0.0, 1.32, 0.105, 0.115, 0.13, 7, 5), SK)                   # 머리
    part(ell(0, 0.012, 1.385, 0.11, 0.115, 0.085, 7, 3), PA)               # 머리카락
    part(cap((0, 0.0, 1.12), (0, 0.0, 1.22), 0.05, 0.045), SK)             # 목
    for s in (-1, 1):
        part(cap((s * 0.2, 0.02, 1.05), (s * 0.22, -0.04, 0.78), 0.055, 0.045), SH)   # 위팔
        part(cap((s * 0.22, -0.04, 0.78), (s * 0.13, -0.3, 0.66), 0.042, 0.035), SK)  # 아래팔
        part(cap((s * 0.1, 0.0, 0.52), (s * 0.11, -0.42, 0.52), 0.085, 0.07), PA)     # 허벅지
        part(cap((s * 0.11, -0.42, 0.52), (s * 0.11, -0.46, 0.06), 0.06, 0.05), PA)    # 정강이
        part(cap((s * 0.11, -0.44, 0.05), (s * 0.11, -0.62, 0.05), 0.05, 0.04, 4), PA)  # 신발
    part(ell(0, -0.04, 0.55, 0.19, 0.17, 0.11, 6, 3), PA)                  # 엉덩이
    me = bpy.data.meshes.new("Fan")
    bm.to_mesh(me)
    bm.free()
    if me.color_attributes:
        me.color_attributes.active_color = me.color_attributes[0]
        me.color_attributes.render_color_index = 0
    ob = bpy.data.objects.new("Fan", me)
    bpy.context.scene.collection.objects.link(ob)
    m = tk.plain_mat("M_Fan", (1, 1, 1), 0, 0.8)
    me.materials.append(m)
    return ob


def net_image():
    import numpy as np
    n = 240
    a = np.zeros((n, n, 4), dtype=np.float32)
    a[..., :3] = 0.05
    w = 3
    for k in range(0, n, 20):
        a[k:k + w, :, 3] = 1
        a[:, k:k + w, 3] = 1
    im = bpy.data.images.new("T_Net", n, n, alpha=True)
    im.pixels.foreach_set(a.ravel())
    p = os.path.join(bb.TEX, "T_Net.png")
    im.filepath_raw = p
    im.file_format = "PNG"
    im.save()
    return im


def main():
    if not os.environ.get("TK_SKIPTEX"):
        print("TILE", bb.bake_tile("ConcreteTile", 4.0, concrete, 1024, 8, bump_dist=0.004))
        print("TILE", bb.bake_tile("PadTile", 3.0, padding, 1024, 8, bump_dist=0.01))
    tk.reset()
    ads, scr, netm, rib = build()
    mats = {
        "conc": (bb.tex_mat("M_Concrete", "ConcreteTile"), 4.0),
        "pad": (bb.tex_mat("M_Padding", "PadTile"), 3.0),
        "glass": (tk.plain_mat("M_Glass", (0.015, 0.025, 0.035), 0.85, 0.08), 1),
        "soffit": (tk.plain_mat("M_Soffit", (0.12, 0.12, 0.125), 0, 0.9), 1),
        "steel": (tk.plain_mat("M_Steel", (0.07, 0.08, 0.1), 0.65, 0.42), 1),
        "roof": (tk.plain_mat("M_Roof", (0.6, 0.62, 0.64), 0.4, 0.45), 1),
        "roofunder": (tk.plain_mat("M_RoofUnder", (0.35, 0.36, 0.38), 0.3, 0.6), 1),
        "rail": (tk.plain_mat("M_Rail", (0.03, 0.03, 0.035), 0.7, 0.35), 1),
        "yellow": (tk.plain_mat("M_Yellow", (0.85, 0.55, 0.02), 0, 0.5), 1),
        "eye": (tk.plain_mat("M_BattersEye", (0.01, 0.028, 0.016), 0, 0.95), 1),
        "lamp": (tk.plain_mat("M_Lamp", (0.85, 0.87, 0.9), 0.0, 0.2, emit=((1.0, 0.97, 0.9), 0.6)), 1),
        "wood": (tk.plain_mat("M_Bench", (0.32, 0.2, 0.1), 0, 0.6), 1),
        "orange": (tk.plain_mat("M_Cooler", (0.85, 0.2, 0.01), 0, 0.4), 1),
        "white": (tk.plain_mat("M_White", (0.8, 0.8, 0.8), 0, 0.4), 1),
    }
    objs = []
    for k, m in MESH.items():
        mat, tile = mats[k]
        ob = m.obj("S_" + k, mat, tile)
        objs.append(ob)
    am = tk.plain_mat("M_Ad", (0.8, 0.8, 0.8), 0, 0.5)
    for name, m in ads:
        objs.append(m.obj(name, am))
    objs.append(scr.obj("Screen", tk.plain_mat("M_Screen", (0.02, 0.02, 0.03), 0, 0.3)))
    objs.append(rib.obj("Ribbon", tk.plain_mat("M_Ribbon", (0.02, 0.02, 0.03), 0, 0.3)))
    im = net_image()
    nmat = bpy.data.materials.new("M_Net")
    nt = nmat.node_tree
    bsdf = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]
    tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = im
    nt.links.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tn.outputs["Alpha"], bsdf.inputs["Alpha"])
    objs.append(netm.obj("Net", nmat))
    for o in objs:
        print(o.name, tk.tris(o))
    print("EXPORT", bb.export_glb(objs, "stadium.glb"))
    # 좌석 위치
    sec = {}
    for s, v in SEATS:
        sec.setdefault(s, []).extend(v)
    with open(os.path.join(bb.OUT, "seats.json"), "w") as f:
        json.dump(sec, f, separators=(",", ":"))
    print("SEATS", len(SEATS), {k: len(v) // 4 for k, v in sec.items()})
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bb.TEX, "stadium.blend"))
    # 좌석·관중
    tk.reset()
    so = seat_model()
    print("EXPORT", bb.export_glb([so], "seat.glb"))
    tk.reset()
    fo = fan_model()
    try:
        r = bb.export_glb([fo], "fan.glb", dict(export_vertex_color="ACTIVE", export_all_vertex_colors=True))
    except TypeError as e:
        print("vc option", e)
        r = bb.export_glb([fo], "fan.glb")
    print("EXPORT", r)
    # 먼 관중용 가벼운 모델 (같은 색 규칙)
    lo = fo.copy(); lo.data = fo.data.copy(); lo.name = "FanLo"; bpy.context.scene.collection.objects.link(lo)
    md = lo.modifiers.new("dc", "DECIMATE"); md.ratio = 0.4
    bb.apply_mods(lo)
    fo.hide_set(True)
    print("EXPORT", bb.export_glb([lo], "fan_lo.glb", dict(export_vertex_color="ACTIVE", export_all_vertex_colors=True)))


main()
