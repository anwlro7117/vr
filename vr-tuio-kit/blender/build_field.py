"""그라운드: 잔디(체크 무늬 깎은 자국)·내야 흙·워닝트랙·마운드·흰 선·베이스·홈플레이트 → ballpark/field.glb

실행: blender -b --factory-startup --python-exit-code 1 -P build_field.py
환경변수 TK_SKIPTEX=1 이면 반복 텍스처 굽기를 건너뛴다(이미 있을 때).
"""
import bpy, bmesh, math, os, sys, random
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bb_common as bb  # noqa: E402
import bb_park_shape as ps  # noqa: E402
tk = bb.tk

GRASS_T, DIRT_T, TRACK_T = 9.0, 4.0, 3.0
random.seed(7)


# ---------------------------------------------------------------- 반복 텍스처
def grass(b, uv, R):
    sep = b.n("ShaderNodeSeparateXYZ"); b.l(uv, sep.inputs[0])
    su = b.mr(b.math("SINE", b.math("MULTIPLY", sep.outputs["X"], bb.TAU)), -0.012, 0.012, 0.0, 1.0)
    sv = b.mr(b.math("SINE", b.math("MULTIPLY", sep.outputs["Y"], bb.TAU)), -0.012, 0.012, 0.0, 1.0)
    chk = b.math("SUBTRACT", b.math("ADD", su, sv), b.math("MULTIPLY", b.math("MULTIPLY", su, sv), 2.0))  # XOR
    iso = bb.torus(b, uv, R, R)
    st_u = bb.noise4(b, bb.torus(b, uv, R * 0.15, R), 30, 3, 0.5)
    st_v = bb.noise4(b, bb.torus(b, uv, R, R * 0.15), 30, 3, 0.5)
    streak = b.fmix(chk, st_v, st_u)
    clump = bb.noise4(b, iso, 13, 4, 0.6)
    blades = bb.noise4(b, iso, 75, 3, 0.6)
    tips = b.mr(bb.voro4(b, iso, 55).outputs["Distance"], 0.0, 0.32, 1.0, 0.0)
    gaps = b.mr(bb.voro4(b, iso, 90, "Distance", "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.08, 1.0, 0.0)
    macro = bb.noise4(b, iso, 0.3, 4, 0.6)
    patch = b.mr(bb.noise4(b, iso, 0.8, 5, 0.6), 0.56, 0.74, 0.0, 1.0)
    DARK, LIGHT = (0.024, 0.066, 0.015), (0.058, 0.135, 0.032)
    c = b.mix(chk, DARK, LIGHT)
    c = b.mix(b.math("MULTIPLY", b.mr(clump, 0.38, 0.66, 0, 1), 0.45), c, (0.014, 0.04, 0.009))
    c = b.mix(b.math("MULTIPLY", b.mr(blades, 0.45, 0.72, 0, 1), 0.5), c, (0.08, 0.16, 0.04))
    c = b.mix(b.math("MULTIPLY", tips, 0.35), c, (0.11, 0.2, 0.055))
    c = b.mix(b.math("MULTIPLY", gaps, 0.45), c, (0.006, 0.018, 0.004))
    c = b.mix(b.math("MULTIPLY", b.mr(streak, 0.42, 0.72, 0, 1), 0.18), c, (0.012, 0.035, 0.008))
    c = b.mix(b.math("MULTIPLY", patch, 0.22), c, (0.085, 0.10, 0.028))
    c = b.mix(b.math("MULTIPLY", b.mr(macro, 0.5, 0.72, 0, 1), 0.25), c, (0.015, 0.045, 0.012))
    h = b.math("ADD", b.math("MULTIPLY", blades, 0.5), b.math("MULTIPLY", clump, 0.35))
    h = b.math("ADD", h, b.math("SUBTRACT", b.math("MULTIPLY", tips, 0.35), b.math("MULTIPLY", gaps, 0.4)))
    return dict(col=c, rough=b.mr(blades, 0.3, 0.7, 0.8, 0.97), h=h)


def dirt(b, uv, R):
    t = bb.torus(b, uv, R, R)
    macro = bb.noise4(b, t, 0.55, 5, 0.6)
    damp = b.mr(macro, 0.5, 0.68, 0.0, 1.0)
    mid = bb.noise4(b, t, 5, 5, 0.6)
    fine = bb.noise4(b, t, 60, 4, 0.65)
    gv = bb.voro4(b, t, 150)
    gc = b.n("ShaderNodeSeparateColor"); b.l(gv.outputs["Color"], gc.inputs[0])
    grain = b.mr(gv.outputs["Distance"], 0.0, 0.5, 1.0, 0.0, "SMOOTHSTEP")
    pv = bb.voro4(b, t, 40)
    pr = b.n("ShaderNodeSeparateColor"); b.l(pv.outputs["Color"], pr.inputs[0])
    peb = b.mr(pv.outputs["Distance"], 0.0, 0.24, 1.0, 0.0, "SMOOTHSTEP")
    hi = b.math("MULTIPLY", peb, b.math("GREATER_THAN", pr.outputs[0], 0.7))
    lo = b.math("MULTIPLY", peb, b.math("LESS_THAN", pr.outputs[0], 0.22))
    scuff = b.mr(bb.noise4(b, bb.torus(b, uv, R, R * 0.35), 3.2, 5, 0.6), 0.6, 0.75, 0.0, 1.0)
    rake = bb.noise4(b, bb.torus(b, uv, R, R * 0.07), 26, 2, 0.5)
    DRY, MID, DAMP = (0.44, 0.20, 0.085), (0.31, 0.13, 0.05), (0.16, 0.06, 0.025)
    c = b.mix(b.mr(mid, 0.35, 0.65, 0, 1), MID, DRY)
    c = b.mix(b.math("MULTIPLY", damp, 0.6), c, DAMP)
    c = b.mix(b.math("MULTIPLY", b.mr(gc.outputs[0], 0.0, 1.0, 0, 1), 0.35), c, (0.5, 0.26, 0.12))
    c = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, grain), 0.35), c, (0.12, 0.05, 0.022))
    c = b.mix(b.math("MULTIPLY", b.mr(fine, 0.4, 0.7, 0, 1), 0.3), c, (0.12, 0.05, 0.022))
    c = b.mix(b.math("MULTIPLY", scuff, 0.4), c, (0.2, 0.08, 0.035))
    c = b.mix(b.math("MULTIPLY", hi, 0.75), c, (0.58, 0.46, 0.34))
    c = b.mix(b.math("MULTIPLY", lo, 0.7), c, (0.05, 0.03, 0.018))
    c = b.mix(b.math("MULTIPLY", b.mr(rake, 0.45, 0.7, 0, 1), 0.12), c, DAMP)
    rough = b.math("SUBTRACT", b.mr(fine, 0.3, 0.7, 0.86, 0.99), b.math("MULTIPLY", damp, 0.12))
    h = b.math("ADD", b.math("MULTIPLY", mid, 0.25), b.math("MULTIPLY", grain, 0.4))
    h = b.math("ADD", h, b.math("MULTIPLY", b.math("ADD", hi, lo), 0.6))
    h = b.math("ADD", h, b.math("MULTIPLY", rake, 0.15))
    h = b.math("SUBTRACT", h, b.math("MULTIPLY", scuff, 0.3))
    return dict(col=c, rough=rough, h=h)


def track(b, uv, R):
    t = bb.torus(b, uv, R, R)
    v = bb.voro4(b, t, 70)
    cr = b.n("ShaderNodeSeparateColor"); b.l(v.outputs["Color"], cr.inputs[0])
    grav = b.mr(v.outputs["Distance"], 0.0, 0.5, 1.0, 0.0, "SMOOTHSTEP")
    macro = bb.noise4(b, t, 0.7, 4, 0.6)
    c = b.ramp(cr.outputs[0], [(0.0, (0.07, 0.025, 0.014)), (0.5, (0.17, 0.062, 0.03)), (1.0, (0.32, 0.13, 0.06))])
    c = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, grav), 0.6), c, (0.03, 0.012, 0.007))
    c = b.mix(b.math("MULTIPLY", b.mr(macro, 0.45, 0.7, 0, 1), 0.3), c, (0.09, 0.035, 0.02))
    return dict(col=c, rough=b.mr(macro, 0.3, 0.7, 0.88, 0.99), h=b.math("ADD", grav, b.math("MULTIPLY", macro, 0.2)))


# ---------------------------------------------------------------- 베이스·플레이트 재질 (굽기)
def _kind_canvas(b, P, co, ao, edge):
    weave = b.noise(b.mapping(co, (1, 1, 1)), 420, 2, 0.5)
    smudge = b.noise(co, 9, 6, 0.6)
    grime = b.mr(b.math("ADD", b.math("MULTIPLY", b.math("SUBTRACT", 1.0, ao), 1.4), b.math("MULTIPLY", smudge, 0.6)), 0.45, 0.85, 0.0, 1.0)
    c = b.mix(b.mr(weave, 0.3, 0.7, 0, 1), (0.74, 0.74, 0.71), (0.86, 0.86, 0.83))
    c = b.mix(b.math("MULTIPLY", grime, P.get("dirt", 0.55)), c, (0.36, 0.22, 0.13))
    return dict(col=c, rough=b.mr(weave, 0.3, 0.7, 0.55, 0.75), metal=0.0, h=b.math("MULTIPLY", weave, 0.5), hs=0.4)


def _kind_blackrubber(b, P, co, ao, edge):
    n = b.noise(co, 60, 3)
    c = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, ao), 0.5), (0.025, 0.025, 0.025), (0.08, 0.05, 0.03))
    return dict(col=c, rough=b.mr(n, 0.3, 0.7, 0.6, 0.8), metal=0.0, h=n, hs=0.2)


tk.KINDS["canvas"] = _kind_canvas
tk.KINDS["blackrubber"] = _kind_blackrubber


def pillow(g, cx, cy, size, h, rot, mat=0):
    """베이스: 위가 살짝 부푼 둥근 사각 쿠션."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=5, use_grid_fill=True)
    for v in bm.verts:
        x, y, z = v.co
        top = z > 0.499
        bulge = (1 - (2 * x) ** 4) * (1 - (2 * y) ** 4) * 0.28 if top else 0.0
        v.co = Vector((x * size, y * size, (z + 0.5) * h + bulge * h - (0.02 if z < -0.499 else 0)))
    bmesh.ops.bevel(bm, geom=[e for e in bm.edges if e.is_manifold and e.calc_face_angle(0) > 0.6], offset=0.012,
                    segments=2, affect="EDGES", clamp_overlap=True)
    R = math.radians(rot)
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        v.co.x = cx + x * math.cos(R) - y * math.sin(R)
        v.co.y = cy + x * math.sin(R) + y * math.cos(R)
    g.add_bm(bm, blk=random.random(), mat=mat, smooth=True)


def slab(g, pts, z0, z1, mat, bev=0.006):
    bm = bmesh.new()
    vs0 = [bm.verts.new((x, y, z0)) for x, y in pts]
    f = bm.faces.new(vs0)
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    top = [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]
    for v in top:
        v.co.z = z1
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if bev:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bev, segments=2, affect="EDGES", clamp_overlap=True)
    g.add_bm(bm, blk=random.random(), mat=mat, smooth=False)


def build_bags():
    g = tk.Geo()
    # 홈플레이트: 흰 윗면 + 검은 고무 테두리
    P = [(-.25, .25), (.25, .25), (.25, 0), (0, -.25), (-.25, 0)]
    slab(g, [(x * 1.06, y * 1.06) for x, y in P], -0.03, 0.006, 1, 0.008)
    slab(g, P, 0.0, 0.014, 0, 0.004)
    # 베이스 3개 (게임 크기 0.5)
    for (x, y) in (ps.B1, ps.B2, ps.B3):
        pillow(g, x, y, 0.46, 0.09, 45, 0)
        slab(g, [(x + .27 * math.cos(math.radians(a)), y + .27 * math.sin(math.radians(a))) for a in (0, 90, 180, 270)],
             -0.02, 0.004, 1, 0.004)
    # 투수판
    slab(g, [(-.3, ps.MOUND - .075), (.3, ps.MOUND - .075), (.3, ps.MOUND + .075), (-.3, ps.MOUND + .075)],
         0.2, 0.262, 0, 0.006)
    ob = g.obj("Bags")
    m = tk.proc_mat("M_Bags_proc", [("canvas", {}), ("blackrubber", {})], bevel_r=0.006)
    ob.data.materials.append(m)
    r = tk.finish(ob, "M_Bags", 1024, 24)
    return ob, r


# ---------------------------------------------------------------- 땅 모양
FRONT = bb.fillet_path(ps.front_raw(), ps.FILLET, 0.8)
FPOLY = ps.field_poly(FRONT)
SQ = ps.SQ
DIAMOND = [(0, 2.2), (ps.B1[0] - 1.6, ps.B1[1]), (0, ps.B2[1] - 2.2), (ps.B3[0] + 1.6, ps.B3[1])]
MOUND_C = (0.0, ps.MOUND - 0.4)


def F(p):
    return bb.poly_sdf(p, FPOLY)


def D(p):
    x, y = p
    arc = max(bb.circle_sdf(p, (0, ps.MOUND - 0.5), 24.0), (abs(x) - y) * SQ - 0.4)
    u = min(arc, bb.circle_sdf(p, ps.B1, 3.0), bb.circle_sdf(p, ps.B3, 3.0),
            bb.seg_dist(p, (0, 0), ps.B1) - 0.9, bb.seg_dist(p, (0, 0), ps.B3) - 0.9,
            bb.circle_sdf(p, (11.5, -1.5), 1.3), bb.circle_sdf(p, (-11.5, -1.5), 1.3))
    u = max(u, -bb.poly_sdf(p, DIAMOND))
    return min(u, bb.circle_sdf(p, MOUND_C, 2.9), bb.circle_sdf(p, (0, 0), 4.2))


def T(p):
    return -F(p) - 3.6


def ground_meshes():
    M = {k: bb.Mesh() for k in ("Grass", "Dirt", "Track")}

    def emit(poly):
        if len(poly) < 3:
            return
        # 클래스 분리
        a = bb.clip(poly, D)
        if len(a) >= 3:
            M["Dirt"].poly([(x, y, 0.0) for x, y in a])
        rest = bb.clip(poly, lambda p: -D(p))
        if len(rest) >= 3:
            t = bb.clip(rest, T)
            if len(t) >= 3:
                M["Track"].poly([(x, y, 0.0) for x, y in t])
            gpoly = bb.clip(rest, lambda p: -T(p))
            if len(gpoly) >= 3:
                M["Grass"].poly([(x, y, 0.0) for x, y in gpoly])

    def cell(x0, y0, s):
        c = (x0 + s / 2, y0 + s / 2)
        hd = s * 0.7072
        fF, fD, fT = F(c), D(c), T(c)
        if fF > hd:
            return
        if abs(fF) > hd and abs(fD) > hd and abs(fT) > hd:
            sq = [(x0, y0), (x0 + s, y0), (x0 + s, y0 + s), (x0, y0 + s)]
            k = "Dirt" if fD < 0 else ("Track" if fT < 0 else "Grass")
            M[k].poly([(x, y, 0.0) for x, y in sq])
            return
        if s > 0.5:
            h = s / 2
            for dx in (0, h):
                for dy in (0, h):
                    cell(x0 + dx, y0 + dy, h)
            return
        sq = [(x0, y0), (x0 + s, y0), (x0 + s, y0 + s), (x0, y0 + s)]
        emit(bb.clip(sq, F))

    S = 8.0
    y = -12.0
    while y < 62:
        x = -56.0
        while x < 56:
            cell(x, y, S)
            x += S
        y += S
    return M


def mound():
    bm = bmesh.new()
    cx, cy = MOUND_C
    rings, segs, R = 22, 64, 2.9
    grid = []
    for i in range(rings + 1):
        r = R * i / rings
        row = []
        for j in range(segs if i else 1):
            a = bb.TAU * j / segs
            x, y = cx + r * math.cos(a), cy + r * math.sin(a)
            # 투수판 주변 평평한 윗면 (뒤쪽 경사가 더 가파름)
            dy = y - ps.MOUND
            rr = math.hypot(x - 0, dy * (1.0 if dy < 0 else 1.25))
            if rr < 0.75:
                z = 0.25
            else:
                k = min(1.0, (rr - 0.75) / (R - 0.75 + (0.0 if dy < 0 else -0.35)))
                z = 0.25 * (0.5 + 0.5 * math.cos(math.pi * k)) - 0.012 * k
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for j in range(segs):
        bm.faces.new((grid[0][0], grid[1][j], grid[1][(j + 1) % segs]))
    for i in range(1, rings):
        for j in range(segs):
            a, b2 = grid[i][j], grid[i][(j + 1) % segs]
            c, d = grid[i + 1][(j + 1) % segs], grid[i + 1][j]
            bm.faces.new((a, d, c, b2))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = True
    return bm


def chalk():
    m = bb.Mesh()
    z = 0.007

    def strip(a, b, w):
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        n = Vector((-d.y, d.x)) * (w / 2)
        m.poly([(*(a - n), z), (*(b - n), z), (*(b + n), z), (*(a + n), z)], weld=False)

    W = 0.1
    for s in (-1, 1):
        # 파울 라인 (타석 밖에서 펜스까지) — 선이 페어 지역 안쪽에 그려지도록
        a = Vector((s * 1.0, 1.0)); b = Vector(ps.pole(s)) * 0.999
        strip(a, b, W)
        # 타석
        x0, x1 = (0.7, 1.9) if s > 0 else (-1.9, -0.7)
        for (p, q) in (((x0, -1), (x1, -1)), ((x1, -1), (x1, 1)), ((x1, 1), (x0, 1)), ((x0, 1), (x0, -1))):
            pp, qq = Vector(p), Vector(q)
            dd = (qq - pp).normalized() * 0.04
            strip(pp - dd, qq + dd, 0.08)
        # 포수석
        strip((s * 0.7, -1.0), (s * 0.7, -3.0), 0.08)
        # 대기 타석 원
        cx = s * 11.5
        for i in range(24):
            a0, a1 = bb.TAU * i / 24, bb.TAU * (i + 1) / 24
            strip((cx + 1.25 * math.cos(a0), -1.5 + 1.25 * math.sin(a0)), (cx + 1.25 * math.cos(a1), -1.5 + 1.25 * math.sin(a1)), 0.07)
    strip((-0.7, -3.0), (0.7, -3.0), 0.08)
    return m


def main():
    if not os.environ.get("TK_SKIPTEX"):
        print("TILE", bb.bake_tile("GrassTile", GRASS_T, grass, 2048, 8, bump_dist=0.004))
        print("TILE", bb.bake_tile("DirtTile", DIRT_T, dirt, 2048, 8, bump_dist=0.003))
        print("TILE", bb.bake_tile("TrackTile", TRACK_T, track, 1024, 8, bump_dist=0.004))
    tk.reset()
    bags, r = build_bags()
    print("BAGS", r)
    M = ground_meshes()
    s = GRASS_T * math.sqrt(2)
    mats = dict(Grass=bb.tex_mat("M_Grass", "GrassTile"), Dirt=bb.tex_mat("M_Dirt", "DirtTile"),
                Track=bb.tex_mat("M_Track", "TrackTile"))
    uvs = dict(Grass=lambda co, n: ((co.x + co.y) / s, (co.y - co.x) / s),
               Dirt=lambda co, n: (co.x / DIRT_T, co.y / DIRT_T),
               Track=lambda co, n: (co.x / TRACK_T, co.y / TRACK_T))
    objs = []
    for k, mm in M.items():
        objs.append(mm.obj(k, uvs[k], mats[k]))
    md = bb.bm_to_obj(mound(), "Mound", mats["Dirt"])
    uvl = md.data.uv_layers.new(name="UVMap")
    for poly in md.data.polygons:
        for li in poly.loop_indices:
            co = md.data.vertices[md.data.loops[li].vertex_index].co
            uvl.data[li].uv = (co.x / DIRT_T, co.y / DIRT_T)
    objs.append(md)
    ch = chalk().obj("Chalk", None, tk.plain_mat("M_Chalk", (0.86, 0.86, 0.84), 0, 0.92))
    objs.append(ch)
    objs.append(bags)
    for o in objs:
        print(o.name, tk.tris(o))
    print("EXPORT", bb.export_glb(objs, "field.glb"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bb.TEX, "field.blend"))


main()
