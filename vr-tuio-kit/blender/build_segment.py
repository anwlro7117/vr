"""통로 한 칸(길이 6m): 벽(왼·오 같은 메시) · 바닥 · 천장 · 기둥+들보 → temple_segment.glb
게임 좌표: 폭 x -3.6~3.6, 높이 0~5, 길이 블렌더 y 0~6 (three.js z 0~-6). 기둥·들보는 y=0.
"""
import sys, os, math, random, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from tk_common import *

CW, CH, SEG = 3.6, 5.0, 6.0


def course(g, z0, z1, lmin, lmax, prot, off=0.0, gap=0.016, tilt=0.007, bev=0.018, x=-CW, y0=0.0, y1=SEG, rough=0.013):
    """한 줄 돌쌓기 (왼쪽 벽, +x 를 바라봄)"""
    ys = [y0]
    y = y0 + off if off > 0 else y0 + random.uniform(lmin, lmax)
    while y < y1 - lmin * 0.6:
        ys.append(y)
        y += random.uniform(lmin, lmax)
    ys.append(y1)
    for a, b in zip(ys, ys[1:]):
        p = prot if isinstance(prot, float) else random.uniform(*prot)
        block(g, x - 0.25, x + p, a + gap / 2, b - gap / 2, z0 + gap / 2, z1 - gap / 2,
              bev=bev, seg=2, cull=("-x",), tilt=tilt, rough=rough)


def meander_band(g, z0, z1, ylen, face_x, prot, units, y_start=0.0, bev=0.0):
    rows = ["X" * 10, ".........."] + MEANDER + ["..........", "X" * 10]
    full = ["".join([r] * units) for r in rows]
    cell = (z1 - z0) / len(rows)
    cw = ylen / (10 * units)
    for c0, c1, r in cells_to_boxes(full):
        block(g, face_x - 0.02, face_x + prot, y_start + c0 * cw, y_start + c1 * cw, z0 + r * cell, z0 + (r + 1) * cell,
              bev=bev, seg=1, cull=("-x",), rough=0.0015, blk=0.5)


def make_wall(seed):
    random.seed(seed)
    g = Geo()
    # 받침돌
    course(g, 0.0, 0.42, 1.3, 2.0, (0.09, 0.11), tilt=0.004)
    block(g, -CW - .2, -CW + .075, 0.0, SEG, 0.42, 0.5, bev=0.02, cull=("-x",), rough=0.004)
    # 몸통 6줄
    hs = [random.uniform(0.44, 0.58) for _ in range(6)]
    k = (3.5 - 0.5) / sum(hs)
    z = 0.5
    for i, h in enumerate(hs):
        course(g, z, z + h * k, 0.8, 1.55, (0.012, 0.05))
        z += h * k
    # 부조 띠 (뒤판 + 미로 무늬)
    for a in (0.0, 1.5, 3.0, 4.5):
        block(g, -CW - .2, -CW + 0.0, a + .006, a + 1.5 - .006, 3.5, 4.1, bev=0.01, cull=("-x",), rough=0.003)
    meander_band(g, 3.52, 4.08, SEG, -CW + 0.0, 0.035, 9)
    # 띠 위 돌림띠, 처마 돌
    block(g, -CW - .2, -CW + .07, 0.0, SEG, 4.1, 4.22, bev=0.02, cull=("-x",), rough=0.004)
    course(g, 4.22, 4.62, 0.9, 1.4, (0.02, 0.035))
    course(g, 4.62, 5.0, 1.2, 1.6, (0.13, 0.15), tilt=0.003)
    return g


def make_floor(seed):
    random.seed(seed)
    g = Geo()
    gap = 0.018
    ls = [random.uniform(0.85, 1.3) for _ in range(6)]
    k = SEG / sum(ls)
    y = 0.0
    for L in ls:
        L *= k
        ws = [random.uniform(0.9, 1.6) for _ in range(6)]
        kw = 7.24 / sum(ws)
        x = -3.62
        for w in ws:
            w *= kw
            top = random.uniform(-0.006, 0.012)
            block(g, x + gap / 2, x + w - gap / 2, y + gap / 2, y + L - gap / 2, top - 0.12, top,
                  bev=0.025, seg=2, cull=("-z",), tilt=0.005, rough=0.01)
            x += w
        y += L
    block(g, -3.62, 3.62, 0.0, SEG, -0.06, -0.022, bev=0.0, cull=("-z", "-x", "+x", "-y", "+y"), rough=0.0, blk=0.1)
    return g


def make_ceil(seed):
    random.seed(seed)
    g = Geo()
    y = 0.0
    while y < SEG - 0.3:
        w = random.uniform(0.7, 1.1)
        if SEG - (y + w) < 0.5:
            w = SEG - y
        b = CH - random.uniform(0.0, 0.05)
        block(g, -3.65, 3.65, y + 0.01, y + w - 0.01, b, b + 0.2, bev=0.02, cull=("+z",), tilt=0.003, rough=0.008)
        y += w
    return g


GLYPH = [".XXX.",
         "X...X",
         "X.X.X",
         "X...X",
         ".XXX.",
         ".....",
         "XX.XX",
         "X...X",
         ".X.X.",
         "X...X",
         "XX.XX",
         "....."]


def pillar(g, s):
    """s=-1 왼쪽, +1 오른쪽. 중심 x = s*3.4, y=0"""
    cx = s * 3.4
    block(g, cx - .45, cx + .45, -.45, .45, 0.0, 0.3, bev=0.03, cull=("-z",), rough=0.008)
    block(g, cx - .4, cx + .4, -.4, .4, 0.3, 0.4, bev=0.02, cull=("-z",), rough=0.005)
    zs = [0.4, 1.3, 2.2, 3.1, 4.0]
    for a, b in zip(zs, zs[1:]):
        block(g, cx - .33, cx + .33, -.33, .33, a + .008, b - .008, bev=0.02, tilt=0.004, rough=0.006)
    # 기둥 앞(-y)·뒤(+y)·안쪽(-s*x) 면에 테두리와 무늬
    cell = 0.075
    H = (4.0 - 0.4 - 0.3) / cell
    rows = (GLYPH * 6)[: int(H // 1)]
    nrows = len(rows)
    z0 = 0.4 + (3.6 - nrows * cell) / 2
    face_runs = cells_to_boxes(rows)
    for face in ("-y", "+y", "in"):
        for c0, c1, r in face_runs:
            a, b = -0.1875 + c0 * cell, -0.1875 + c1 * cell
            za, zb = z0 + r * cell, z0 + (r + 1) * cell
            if face == "-y":
                block(g, cx + a, cx + b, -.35, -.33, za, zb, bev=0.0, cull=("+y",), rough=0.0, blk=0.5)
            elif face == "+y":
                block(g, cx - b, cx - a, .33, .35, za, zb, bev=0.0, cull=("-y",), rough=0.0, blk=0.5)
            else:
                xin = cx - s * 0.33
                x0, x1 = (xin - 0.02, xin) if s > 0 else (xin, xin + 0.02)
                block(g, x0, x1, a, b, za, zb, bev=0.0, cull=("+x" if s > 0 else "-x",), rough=0.0, blk=0.5)
    # 머리
    block(g, cx - .4, cx + .4, -.4, .4, 4.0, 4.12, bev=0.02, rough=0.005)
    block(g, cx - .45, cx + .45, -.45, .45, 4.12, 4.48, bev=0.03, rough=0.006)


def make_trim(seed):
    random.seed(seed)
    g = Geo()
    for s in (-1, 1):
        pillar(g, s)
    # 들보: 세 토막
    for a, b in ((-3.62, -1.2), (-1.2, 1.2), (1.2, 3.62)):
        block(g, a + .006, b - .006, -.38, .38, 4.48, 5.0, bev=0.025, rough=0.007, tilt=0.002)
    # 들보 앞·뒤 미로 무늬
    rows = ["X" * 10, ".........."] + MEANDER + ["..........", "X" * 10]
    units = 16
    full = ["".join([r] * units) for r in rows]
    cell = 0.4 / len(rows)
    cw = 0.444
    x0 = -units * cw / 2
    for c0, c1, r in cells_to_boxes(full):
        a, b = x0 + c0 * cw / 10, x0 + c1 * cw / 10
        za, zb = 4.54 + r * cell, 4.54 + (r + 1) * cell
        block(g, a, b, -.405, -.38, za, zb, bev=0.0, cull=("+y",), rough=0.0, blk=0.5)
        block(g, a, b, .38, .405, za, zb, bev=0.0, cull=("-y",), rough=0.0, blk=0.5)
    return g


def main():
    reset()
    random.seed(7)
    res = {}
    wall = make_wall(11).obj("Wall")
    floor = make_floor(23).obj("Floor")
    ceil = make_ceil(5).obj("Ceil")
    trim = make_trim(3).obj("Trim")
    STONE_W = dict(dark=(0.15, 0.13, 0.10), light=(0.56, 0.51, 0.42), crack=0.8, dirt=0.8, edgewear=0.55, streak=0.4)
    wall.data.materials.append(proc_mat("P_Wall", [("stone", STONE_W)]))
    floor.data.materials.append(proc_mat("P_Floor", [("stone", dict(dark=(0.13, 0.115, 0.095), light=(0.5, 0.455, 0.385),
                                                                     scale=1.6, rough=(0.5, 0.88), edgewear=0.8, crack=0.9, dirt=0.9, blkvar=1.4, streak=0.0, crackw=1.3))]))
    ceil.data.materials.append(proc_mat("P_Ceil", [("stone", dict(dark=(0.035, 0.03, 0.026), light=(0.17, 0.145, 0.115), dirt=0.9, crack=0.5, streak=0.6))]))
    trim.data.materials.append(proc_mat("P_Trim", [("stone", dict(STONE_W, light=(0.7, 0.63, 0.5), blkvar=0.6))], bevel_r=0.008))
    only = os.environ.get("TK_ONLY")
    for ob, mname, r in ((wall, "M_Wall", 2048), (floor, "M_Floor", 2048), (trim, "M_Trim", 2048), (ceil, "M_Ceil", 1024)):
        if only and ob.name not in only.split(","):
            unwrap(ob)
            final_mat(ob, mname)
            continue
        res[ob.name] = finish(ob, mname, r, samples=int(os.environ.get("TK_SAMPLES", 32)))
    wr = bpy.data.objects.new("Wall_R", wall.data)
    bpy.context.scene.collection.objects.link(wr)
    wr.rotation_euler.z = math.pi
    wr.location.y = SEG
    wall.name = "Wall_L"
    out = export([wall, wr, floor, ceil, trim], "temple_segment.glb")
    out["tris"] = {o.name: tris(o) for o in (wall, floor, ceil, trim)}
    out["bake"] = res
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "temple_segment.blend"))
    print("@@JSON@@" + json.dumps(out, default=str))


main()
