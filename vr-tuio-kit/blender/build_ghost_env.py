"""유령 잡기 무대 3곳 → ghost/env_hall.glb (엘리베이터 홀·복도), env_parking.glb (지하 주차장), env_roof.glb (한밤의 옥상)

카메라(게임)는 원점 높이 1.28m 에서 앞(+Y)·왼쪽(-X)·오른쪽(+X) 세 벽을 본다. 유령 판은 카메라에서 약 3.4m.
그래서 무대는 카메라 둘레 5m 안쪽을 비워 두고 그 너머를 꾸민다.
넓은 면(벽·바닥)은 반복 텍스처를 구워 월드 좌표 UV 로 깐다. TK_SKIPTEX=1 이면 굽기 생략.
실행: blender -b --factory-startup --python-exit-code 1 -P build_ghost_env.py
"""
import bpy, bmesh, math, os, sys, random
import numpy as np
from mathutils import Vector, Matrix, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_common as gc  # noqa: E402
bb, tk, V, TAU = gc.bb, gc.tk, gc.V, gc.TAU
FONT = "C:/Windows/Fonts/malgunbd.ttf"


# ---------------------------------------------------------------- 반복 텍스처
def t_wall(col_a, col_b, grime=0.5):
    def f(b, uv, R):
        t = bb.torus(b, uv, R, R)
        streak = bb.noise4(b, bb.torus(b, uv, R * 6, R * 0.4), 2.5, 4, 0.6)
        macro = bb.noise4(b, t, 0.8, 5, 0.6)
        fine = bb.noise4(b, t, 60, 3, 0.5)
        peel = b.mr(bb.noise4(b, t, 2.2, 6, 0.7, dist=0.4), 0.66, 0.7, 0, 1)
        crack = b.mr(bb.voro4(b, t, 1.5, "Distance", "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.006, 1, 0)
        crack = b.math("MULTIPLY", crack, b.mr(bb.noise4(b, t, 1.3, 3), 0.55, 0.62, 0, 1))
        c = b.mix(b.mr(macro, 0.35, 0.65, 0, 1), col_a, col_b)
        c = b.mix(b.math("MULTIPLY", b.mr(streak, 0.45, 0.75, 0, 1), grime), c, tuple(x * 0.55 for x in col_a))
        c = b.mix(b.math("MULTIPLY", peel, 0.85), c, (0.42, 0.4, 0.36))
        c = b.mix(b.math("MULTIPLY", crack, 0.8), c, (0.08, 0.075, 0.07))
        c = b.mix(b.math("MULTIPLY", b.mr(fine, 0.4, 0.7, 0, 1), 0.12), c, (0.2, 0.2, 0.2))
        h = b.math("ADD", b.math("MULTIPLY", fine, 0.15), b.math("SUBTRACT", b.math("MULTIPLY", peel, -0.4), b.math("MULTIPLY", crack, 0.6)))
        return dict(col=c, rough=b.mr(peel, 0, 1, 0.55, 0.85), h=h)
    return f


def t_terrazzo(b, uv, R):
    sep = b.n("ShaderNodeSeparateXYZ"); b.l(uv, sep.inputs[0])
    gx = b.math("ABSOLUTE", b.math("SINE", b.math("MULTIPLY", sep.outputs["X"], math.pi * 4)))
    gy = b.math("ABSOLUTE", b.math("SINE", b.math("MULTIPLY", sep.outputs["Y"], math.pi * 4)))
    grout = b.math("MAXIMUM", b.mr(gx, 0.0, 0.03, 1, 0), b.mr(gy, 0.0, 0.03, 1, 0))
    t = bb.torus(b, uv, R, R)
    chips = bb.voro4(b, t, 90, "Color")
    cd = bb.voro4(b, t, 90, "Distance")
    chip = b.mr(cd.outputs["Distance"], 0.25, 0.32, 1, 0)
    macro = bb.noise4(b, t, 1.2, 5, 0.6)
    dirt = b.mr(bb.noise4(b, t, 3, 5, 0.65), 0.55, 0.75, 0, 1)
    c = b.mix(b.mr(macro, 0.35, 0.65, 0, 1), (0.45, 0.43, 0.4), (0.55, 0.53, 0.5))
    chipc = b.mix(0.5, chips.outputs["Color"], (0.35, 0.33, 0.3))
    c = b.mix(b.math("MULTIPLY", chip, 0.7), c, chipc)
    c = b.mix(b.math("MULTIPLY", dirt, 0.5), c, (0.22, 0.2, 0.18))
    c = b.mix(grout, c, (0.12, 0.11, 0.1))
    h = b.math("SUBTRACT", b.math("MULTIPLY", chip, 0.1), b.math("MULTIPLY", grout, 0.8))
    return dict(col=c, rough=b.fmix(grout, b.mr(dirt, 0, 1, 0.3, 0.6), 0.9), h=h)


def t_epoxy(b, uv, R):
    t = bb.torus(b, uv, R, R)
    macro = bb.noise4(b, t, 0.9, 5, 0.6)
    tire = bb.noise4(b, bb.torus(b, uv, R * 0.25, R * 5), 1.5, 4, 0.6)
    wear = b.mr(bb.noise4(b, t, 2.5, 6, 0.65, dist=0.3), 0.55, 0.72, 0, 1)
    stain = b.mr(bb.noise4(b, t, 1.6, 6, 0.7, dist=0.5), 0.62, 0.72, 0, 1)
    fine = bb.noise4(b, t, 80, 3, 0.5)
    c = b.mix(b.mr(macro, 0.35, 0.65, 0, 1), (0.07, 0.2, 0.13), (0.1, 0.27, 0.17))
    c = b.mix(b.math("MULTIPLY", wear, 0.7), c, (0.3, 0.32, 0.28))
    c = b.mix(b.math("MULTIPLY", b.mr(tire, 0.55, 0.75, 0, 1), 0.6), c, (0.03, 0.035, 0.03))
    c = b.mix(b.math("MULTIPLY", stain, 0.7), c, (0.03, 0.03, 0.025))
    return dict(col=c, rough=b.mr(wear, 0, 1, 0.18, 0.7), h=b.math("ADD", b.math("MULTIPLY", fine, 0.1), b.math("MULTIPLY", wear, -0.2)))


def t_urethane(b, uv, R):
    t = bb.torus(b, uv, R, R)
    macro = bb.noise4(b, t, 0.8, 5, 0.6)
    fade = b.mr(bb.noise4(b, t, 1.8, 6, 0.65, dist=0.4), 0.5, 0.7, 0, 1)
    crack = b.mr(bb.voro4(b, t, 2.2, "Distance", "DISTANCE_TO_EDGE").outputs["Distance"], 0.0, 0.008, 1, 0)
    crack = b.math("MULTIPLY", crack, b.mr(bb.noise4(b, t, 1.1, 3), 0.5, 0.6, 0, 1))
    puddle = b.mr(bb.noise4(b, t, 1.2, 4, 0.6), 0.68, 0.72, 0, 1)
    fine = bb.noise4(b, t, 70, 3, 0.5)
    c = b.mix(b.mr(macro, 0.35, 0.65, 0, 1), (0.1, 0.3, 0.18), (0.14, 0.38, 0.22))
    c = b.mix(b.math("MULTIPLY", fade, 0.7), c, (0.3, 0.38, 0.32))
    c = b.mix(b.math("MULTIPLY", crack, 0.9), c, (0.06, 0.06, 0.055))
    c = b.mix(b.math("MULTIPLY", puddle, 0.4), c, (0.04, 0.1, 0.07))
    rough = b.fmix(puddle, b.mr(fade, 0, 1, 0.45, 0.75), 0.08)
    return dict(col=c, rough=rough, h=b.math("SUBTRACT", b.math("MULTIPLY", fine, 0.12), b.math("MULTIPLY", crack, 0.8)))


def t_concrete(b, uv, R):
    t = bb.torus(b, uv, R, R)
    macro = bb.noise4(b, t, 0.6, 5, 0.6)
    mid = bb.noise4(b, t, 4, 5, 0.6)
    fine = bb.noise4(b, t, 70, 3, 0.6)
    pores = b.mr(bb.voro4(b, t, 60).outputs["Distance"], 0.0, 0.12, 1.0, 0.0)
    stain = b.mr(bb.noise4(b, t, 1.2, 6, 0.65, dist=0.3), 0.58, 0.75, 0, 1)
    c = b.mix(b.mr(macro, 0.35, 0.65, 0, 1), (0.3, 0.295, 0.28), (0.44, 0.43, 0.41))
    c = b.mix(b.math("MULTIPLY", b.mr(mid, 0.4, 0.7, 0, 1), 0.25), c, (0.22, 0.215, 0.2))
    c = b.mix(b.math("MULTIPLY", stain, 0.45), c, (0.16, 0.15, 0.13))
    c = b.mix(b.math("MULTIPLY", pores, 0.5), c, (0.1, 0.1, 0.095))
    h = b.math("SUBTRACT", b.math("ADD", b.math("MULTIPLY", mid, 0.3), b.math("MULTIPLY", fine, 0.3)), b.math("MULTIPLY", pores, 0.5))
    return dict(col=c, rough=b.mr(fine, 0.3, 0.7, 0.78, 0.95), h=h)


TILES = [("GhWallTile", 3.0, t_wall((0.72, 0.7, 0.6), (0.8, 0.78, 0.68))),
         ("GhWallLowTile", 3.0, t_wall((0.2, 0.3, 0.27), (0.25, 0.36, 0.32), 0.3)),
         ("GhTerrazzoTile", 2.0, t_terrazzo),
         ("GhEpoxyTile", 4.0, t_epoxy),
         ("GhUrethaneTile", 4.0, t_urethane),
         ("GhConcreteTile", 4.0, t_concrete)]
TSIZE = {n: s for n, s, _ in TILES}


def window_image(name="T_GhWindows", W=256, H=1024, seed=3):
    """아파트 벽면: 가로 4칸 × 16층 창문 (켜진 창은 노랗게·하얗게). 같은 그림을 빛(emissive)으로도 쓴다."""
    rng = np.random.default_rng(seed)
    img = np.zeros((H, W, 4), np.float32)
    img[..., :3] = (0.035, 0.037, 0.045)
    img[..., 3] = 1
    cw, ch = W // 4, H // 16
    for fy in range(16):
        for fx in range(4):
            x0, y0 = fx * cw + int(cw * 0.12), fy * ch + int(ch * 0.25)
            x1, y1 = fx * cw + int(cw * 0.88), fy * ch + int(ch * 0.8)
            u = rng.random()
            if u < 0.38:
                col = (1.0, 0.78, 0.45) if rng.random() < 0.7 else (0.85, 0.92, 1.0)
                col = tuple(c * rng.uniform(0.6, 1.0) for c in col)
            elif u < 0.45:
                col = (0.35, 0.55, 0.9)          # 텔레비전 빛
            else:
                col = (0.012, 0.014, 0.02)
            img[y0:y1, x0:x1, :3] = col
            img[y0:y1, x0 + (x1 - x0) // 2 - 1:x0 + (x1 - x0) // 2 + 1, :3] *= 0.4   # 창틀
            img[fy * ch + int(ch * 0.82):fy * ch + int(ch * 0.9), fx * cw:(fx + 1) * cw, :3] = (0.07, 0.07, 0.08)  # 난간
    im = bpy.data.images.new(name, W, H, alpha=False)
    im.pixels.foreach_set(img.ravel())
    p = os.path.join(bb.TEX, name + ".png")
    im.filepath_raw = p; im.file_format = "PNG"; im.save()
    return p


# ---------------------------------------------------------------- 조립 도구
class Env:
    """재질별 조각 모음. 텍스처 재질은 월드 좌표 UV."""

    def __init__(self):
        self.P = gc.Part()
        self.tex = {}

    def tmat(self, key, tile, emissive=None):
        self.P.mats[key] = bb.tex_mat("M_" + key, tile)
        self.P.blob[key] = False
        self.P.bms.setdefault(key, bmesh.new())
        self.tex[key] = TSIZE[tile]
        return key

    def pmat(self, key, color, rough=0.5, metal=0.0, emit=None):
        return self.P.mat(key, color, rough, metal, emit)

    def quad(self, key, pts):
        bm = self.P._bm(key)
        vs = [bm.verts.new(p) for p in pts]
        bm.faces.new(vs)

    def wall(self, key, a, b2, z0, z1, flip=False, off=0.0):
        """세로 벽 사각형 (a→b2, 바닥 z0 ~ z1). 앞면 = 진행 방향의 왼쪽 (flip 이면 오른쪽). off = 앞쪽으로 띄우기."""
        a, b2 = V((a[0], a[1], 0)), V((b2[0], b2[1], 0))
        d = (b2 - a).normalized()
        n = V((-d.y, d.x, 0)) * off
        pts = [a + n + V((0, 0, z0)), b2 + n + V((0, 0, z0)), b2 + n + V((0, 0, z1)), a + n + V((0, 0, z1))]
        self.quad(key, pts if flip else pts[::-1])

    def floor(self, key, x0, x1, y0, y1, z=0.0, down=False):
        pts = [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)]
        self.quad(key, pts[::-1] if down else pts)

    def text(self, key, body, size, loc, rot_z=0.0, face="-Y", depth=0.004, font=FONT):
        """글씨를 메시로 (벽에 붙이는 표지)."""
        cu = bpy.data.curves.new("txt", "FONT")
        cu.body = body
        cu.font = bpy.data.fonts.load(font, check_existing=True)
        cu.size = size
        cu.extrude = depth
        cu.align_x, cu.align_y = "CENTER", "CENTER"
        cu.resolution_u = 2
        ob = bpy.data.objects.new("txt", cu)
        bpy.context.scene.collection.objects.link(ob)
        dg = bpy.context.evaluated_depsgraph_get()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
        bpy.data.objects.remove(ob)
        bpy.data.curves.remove(cu)
        bpy.context.view_layer.update()
        # 글씨는 XY 평면 → 세워서 face 방향을 보게
        R = {"-Y": Matrix.Rotation(math.pi / 2, 4, "X"),
             "+Y": Matrix.Rotation(math.pi, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X"),
             "+X": Matrix.Rotation(math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X"),
             "-X": Matrix.Rotation(-math.pi / 2, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X")}[face]
        me.transform(Matrix.Translation(V(loc)) @ R)
        self.P._bm(key).from_mesh(me)
        bpy.data.meshes.remove(me)

    def build(self, name):
        objs = []
        for key, bm in self.P.bms.items():
            if not bm.verts:
                continue
            ob = bb.bm_to_obj(bm, f"{name}_{key}")
            ob.data.materials.append(self.P.mats[key])
            if key in self.tex:
                bb.set_box_uv(ob, self.tex[key])
            objs.append(ob)
        self.P.bms = {}
        return objs


def door_frame(E, key, c, w, h, face, depth=0.12, t=0.07):
    """벽에 붙은 문틀 (c = 문 아래 가운데, face = 문이 보는 방향 '+X','-X','+Y','-Y')."""
    nx, ny = {"+X": (1, 0), "-X": (-1, 0), "+Y": (0, 1), "-Y": (0, -1)}[face]
    tx, ty = -ny, nx
    cx, cy = c[0] + nx * depth / 2, c[1] + ny * depth / 2
    sz = lambda along, out, up: (abs(tx) * along + abs(nx) * out, abs(ty) * along + abs(ny) * out, up)
    for s in (-1, 1):
        E.P.box(key, (cx + tx * s * (w / 2 + t / 2), cy + ty * s * (w / 2 + t / 2), h / 2), sz(t, depth, h))
    E.P.box(key, (cx, cy, h + t / 2), sz(w + 2 * t, depth, t))


def fluorescent(E, c, length, along="Y", on=True):
    E.P.box("lampbox", c, (0.16, length, 0.05) if along == "Y" else (length, 0.16, 0.05))
    E.P.box("lampon" if on else "lampoff", (c[0], c[1], c[2] - 0.03), (0.1, length * 0.95, 0.02) if along == "Y" else (length * 0.95, 0.1, 0.02))


def base_mats(E):
    E.pmat("lampbox", (0.85, 0.85, 0.82), 0.5)
    E.pmat("lampon", (0.9, 1.0, 0.95), 0.4, emit=((0.85, 1.0, 0.92), 4.0))
    E.pmat("lampoff", (0.5, 0.52, 0.5), 0.4)
    E.pmat("steel", (0.62, 0.63, 0.65), 0.28, metal=1.0)
    E.pmat("dark", (0.04, 0.04, 0.045), 0.6)
    E.pmat("white", (0.85, 0.85, 0.82), 0.6)
    E.pmat("red", (0.6, 0.04, 0.03), 0.4)
    E.pmat("exitg", (0.1, 0.9, 0.35), 0.4, emit=((0.1, 1.0, 0.35), 3.0))


# ---------------------------------------------------------------- 1. 엘리베이터 홀 + 복도
def hall():
    E = Env(); base_mats(E)
    E.tmat("wall", "GhWallTile"); E.tmat("low", "GhWallLowTile"); E.tmat("floor", "GhTerrazzoTile"); E.tmat("ceil", "GhConcreteTile")
    E.pmat("doorm", (0.18, 0.15, 0.13), 0.45, metal=0.6)
    E.pmat("plate", (0.75, 0.62, 0.3), 0.3, metal=1.0)
    E.pmat("disp", (1.0, 0.15, 0.08), 0.4, emit=((1.0, 0.18, 0.08), 3.0))
    E.pmat("paper", (0.9, 0.88, 0.8), 0.8)
    E.pmat("paper2", (0.95, 0.85, 0.5), 0.8)
    E.pmat("cork", (0.45, 0.32, 0.2), 0.8)
    E.pmat("sky", (0.08, 0.12, 0.3), 0.3, emit=((0.12, 0.2, 0.45), 1.2))
    E.pmat("moon", (1, 0.96, 0.8), 0.3, emit=((1, 0.95, 0.75), 6.0))
    X0, X1, Y0, Y1, H = -5.5, 5.5, -5.0, 4.5, 2.7
    CW, CL, CH = 1.3, 26.0, 2.6
    LOW = 1.0
    # 바닥·천장
    E.floor("floor", X0, X1, Y0, Y1)
    E.floor("floor", -CW, CW, Y1, CL)
    E.floor("ceil", X0, X1, Y0, Y1, H, down=True)
    E.floor("ceil", -CW, CW, Y1, CL, CH, down=True)
    E.wall("ceil", (CW, Y1), (-CW, Y1), CH, H)          # 복도 입구 위 턱
    def wall2(a, b2, z1=H):
        E.wall("low", a, b2, 0, LOW); E.wall("wall", a, b2, LOW, z1)
        E.wall("dark", a, b2, LOW - 0.02, LOW + 0.02, off=0.006)  # 경계 띠 (살짝 앞에)
    # 홀 벽 (안쪽을 보게: 진행 방향 왼쪽이 앞)
    wall2((X0, Y1), (X0, Y0))     # 왼쪽 (x=-5.5), 앞 +X
    wall2((X1, Y0), (X1, Y1))     # 오른쪽
    wall2((X0, Y0), (X1, Y0))     # 뒤
    wall2((X1, Y1), (CW, Y1)); wall2((-CW, Y1), (X0, Y1))   # 앞 (복도 입구 양옆)
    # 복도 벽
    wall2((CW, Y1), (CW, CL), CH); wall2((-CW, CL), (-CW, Y1), CH); wall2((CW, CL), (-CW, CL), CH)
    # 엘리베이터 두 대 (왼쪽 벽)
    for yc in (-1.6, 1.6):
        door_frame(E, "steel", (X0, yc), 1.1, 2.15, "+X", 0.16, 0.12)
        for s in (-1, 1):
            E.P.box("steel", (X0 + 0.03, yc + s * 0.276, 1.075), (0.03, 0.54, 2.15))
        E.P.box("dark", (X0 + 0.05, yc, 1.075), (0.01, 0.012, 2.15))
        E.P.box("dark", (X0 + 0.02, yc, 2.48), (0.04, 0.4, 0.16))             # 층 표시
        E.text("disp", "13", 0.12, (X0 + 0.045, yc - 0.06, 2.48), face="+X", depth=0.003)
        E.P.box("disp", (X0 + 0.045, yc + 0.11, 2.48), (0.004, 0.05, 0.05))
    E.P.box("steel", (X0 + 0.02, 0.0, 1.15), (0.03, 0.12, 0.26))                # 호출 버튼 판
    for dz in (0.05, -0.05):
        E.P.cap("white", (X0 + 0.035, 0, 1.15 + dz), (X0 + 0.045, 0, 1.15 + dz), 0.022, 0.022, 14, ends=False)
    # 세대 현관문 두 개 (오른쪽 벽) + 호수 + 도어락
    for yc, num in ((-2.0, "1301"), (2.0, "1302")):
        door_frame(E, "doorm", (X1, yc), 0.95, 2.1, "-X", 0.14, 0.08)
        E.P.box("doorm", (X1 - 0.03, yc, 1.05), (0.04, 0.95, 2.1))
        E.P.box("dark", (X1 - 0.06, yc - 0.36, 1.0), (0.03, 0.08, 0.18))       # 도어락
        E.P.box("steel", (X1 - 0.08, yc - 0.36, 0.92), (0.03, 0.12, 0.025))   # 손잡이
        E.P.box("plate", (X1 - 0.02, yc, 2.34), (0.01, 0.34, 0.12))
        E.text("dark", num, 0.09, (X1 - 0.026, yc, 2.34), face="-X", depth=0.002)
        E.P.box("dark", (X1 - 0.02, yc + 0.6, 1.4), (0.02, 0.09, 0.12))        # 초인종
    # 소화전함
    E.P.box("red", (X1 - 0.08, 0.0, 1.15), (0.16, 0.65, 0.9))
    E.P.box("white", (X1 - 0.161, 0.0, 1.38), (0.004, 0.45, 0.14))
    E.text("red", "소화전", 0.09, (X1 - 0.165, 0.0, 1.38), face="-X", depth=0.002)
    # 앞 벽: 게시판, 비상구 표시, 소화기
    E.P.box("cork", (-3.3, Y1 - 0.02, 1.55), (1.6, 0.03, 1.0))
    E.P.box("steel", (-3.3, Y1 - 0.035, 1.55), (1.66, 0.01, 1.06))
    E.P.box("cork", (-3.3, Y1 - 0.04, 1.55), (1.6, 0.01, 1.0))
    rnd = random.Random(5)
    for i in range(7):
        x = -3.95 + 0.22 * i + rnd.uniform(-0.03, 0.03)
        E.P.box("paper" if i % 3 else "paper2", (x, Y1 - 0.048, 1.55 + rnd.uniform(-0.25, 0.25)), (0.18, 0.004, rnd.uniform(0.22, 0.32)))
    E.text("dark", "알림판", 0.09, (-3.3, Y1 - 0.05, 2.16), depth=0.002)
    E.P.box("exitg", (0, Y1 - 0.06, CH - 0.15), (0.5, 0.06, 0.18))
    E.text("dark", "비상구", 0.08, (0.05, Y1 - 0.095, CH - 0.15), depth=0.002)
    E.P.cap("red", (3.0, Y1 - 0.15, 0.0), (3.0, Y1 - 0.15, 0.5), 0.08, 0.08, 16, ends=False)
    E.P.ell("red", (3.0, Y1 - 0.15, 0.5), (0.08, 0.08, 0.05), 16, 8)
    E.P.cap("dark", (3.0, Y1 - 0.15, 0.54), (3.05, Y1 - 0.2, 0.6), 0.015, 0.012, 8)
    # 복도 문들 + 창 끝
    for i, y in enumerate(range(7, 25, 4)):
        for s in (-1, 1):
            if (i + (s > 0)) % 2:
                continue
            x = s * CW
            face = "-X" if s > 0 else "+X"
            door_frame(E, "doorm", (x, y), 0.9, 2.05, face, 0.1, 0.06)
            E.P.box("doorm", (x - s * 0.025, y, 1.03), (0.03, 0.9, 2.05))
            E.P.box("plate", (x - s * 0.015, y, 2.25), (0.01, 0.28, 0.1))
    E.P.box("dark", (0, CL - 0.03, 1.5), (1.5, 0.06, 1.3))                     # 끝 창문틀
    E.P.box("sky", (0, CL - 0.05, 1.5), (1.4, 0.02, 1.2))
    E.P.box("dark", (0, CL - 0.07, 1.5), (0.04, 0.02, 1.2))
    E.P.ell("moon", (0.35, CL - 0.06, 1.8), (0.09, 0.005, 0.09), 16, 8)
    # 형광등 (몇 개는 꺼짐)
    fluorescent(E, (-2.5, -1.5, H - 0.03), 1.2); fluorescent(E, (2.5, -1.5, H - 0.03), 1.2)
    fluorescent(E, (-2.5, 2.2, H - 0.03), 1.2, on=False); fluorescent(E, (2.5, 2.2, H - 0.03), 1.2)
    for i, y in enumerate(range(6, 26, 3)):
        fluorescent(E, (0, y, CH - 0.03), 1.2, on=(i % 3 != 1))
    return E.build("Hall")


# ---------------------------------------------------------------- 2. 지하 주차장
def car(E, c, rot, col, rnd):
    key = "car_%d_%d_%d" % tuple(int(x * 100) for x in col)
    if key not in E.P.mats:
        E.pmat(key, col, 0.25, metal=0.6)
    q = Quaternion((0, 0, 1), rot)
    L, W = 4.4, 1.8
    bm0 = len(E.P._bm(key).verts)

    def B(k, cc, s, bev=0.05):
        before = len(E.P._bm(k).verts)
        E.P.box(k, cc, s, bev)
        bm = E.P._bm(k)
        bm.verts.ensure_lookup_table()
        for v in bm.verts[before:]:
            v.co = V(c) + q @ v.co
    B(key, (0, 0, 0.62), (L, W, 0.6), 0.12)
    # 지붕 (사다리꼴)
    before = len(E.P._bm(key).verts)
    E.P.box(key, (-0.15, 0, 1.12), (2.2, 1.6, 0.46), 0.1)
    bm = E.P._bm(key); bm.verts.ensure_lookup_table()
    for v in bm.verts[before:]:
        if v.co.z > 1.12:
            v.co.x = -0.15 + (v.co.x + 0.15) * 0.72
            v.co.y *= 0.9
        v.co = V(c) + q @ v.co
    before = len(E.P._bm("glass").verts)
    E.P.box("glass", (-0.15, 0, 1.13), (2.22, 1.62, 0.36), 0.08)
    bm = E.P._bm("glass"); bm.verts.ensure_lookup_table()
    for v in bm.verts[before:]:
        if v.co.z > 1.13:
            v.co.x = -0.15 + (v.co.x + 0.15) * 0.74
            v.co.y *= 0.91
        v.co = V(c) + q @ v.co
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = V((sx * 1.35, sy * 0.86, 0.33))
            a, b2 = p - V((0, 0.12, 0)), p + V((0, 0.12, 0))
            E.P.cap("tire", V(c) + q @ a, V(c) + q @ b2, 0.33, 0.33, 18, ends=False)
            E.P.cap("hub", V(c) + q @ (p + V((0, sy * 0.125, 0))), V(c) + q @ (p + V((0, sy * 0.13, 0))), 0.18, 0.18, 14, ends=False)
    for sy in (-1, 1):
        B("headl", (L / 2 - 0.02, sy * 0.62, 0.72), (0.06, 0.32, 0.12), 0.02)
        B("taill", (-L / 2 + 0.02, sy * 0.66, 0.78), (0.06, 0.28, 0.1), 0.02)
    B("dark", (L / 2 + 0.01, 0, 0.45), (0.06, 1.5, 0.18), 0.03)
    B("dark", (-L / 2 - 0.01, 0, 0.45), (0.06, 1.5, 0.18), 0.03)


def parking():
    E = Env(); base_mats(E)
    E.tmat("floor", "GhEpoxyTile"); E.tmat("conc", "GhConcreteTile"); E.tmat("wall", "GhWallTile")
    E.pmat("line", (0.85, 0.85, 0.8), 0.6)
    E.pmat("yellow", (0.95, 0.72, 0.08), 0.5)
    E.pmat("band", (0.1, 0.42, 0.25), 0.5)
    E.pmat("pipe", (0.55, 0.55, 0.52), 0.4, metal=0.5)
    E.pmat("pipered", (0.55, 0.06, 0.05), 0.45)
    E.pmat("glass", (0.02, 0.025, 0.03), 0.05, metal=0.2)
    E.pmat("tire", (0.02, 0.02, 0.022), 0.8)
    E.pmat("hub", (0.5, 0.5, 0.52), 0.3, metal=1.0)
    E.pmat("headl", (0.9, 0.9, 0.85), 0.2)
    E.pmat("taill", (0.5, 0.03, 0.03), 0.3)
    X0, X1, Y0, Y1, H = -22.0, 22.0, -14.0, 40.0, 3.0
    E.floor("floor", X0, X1, Y0, Y1)
    E.floor("conc", X0, X1, Y0, Y1, H, down=True)
    E.wall("conc", (X0, Y1), (X0, Y0), 0, H); E.wall("conc", (X1, Y0), (X1, Y1), 0, H)
    E.wall("conc", (X0, Y0), (X1, Y0), 0, H); E.wall("conc", (X1, Y1), (X0, Y1), 0, H)
    # 기둥 + 아래 띠 + B2
    for x in (-15.0, -6.5, 6.5, 15.0):
        for y in (-6.0, 2.0, 10.0, 18.0, 26.0, 34.0):
            E.P.box("white", (x, y, H / 2), (0.7, 0.7, H))
            E.P.box("band", (x, y, 0.6), (0.72, 0.72, 1.2))
            E.P.box("yellow", (x, y, 1.23), (0.72, 0.72, 0.06))
            sides = [("-Y", 0, -0.362)] if y > 0 else [("+Y", 0, 0.362)]
            sides.append(("-X", -0.362, 0) if x > 0 else ("+X", 0.362, 0))
            for face, dx, dy in sides:       # 카메라(원점) 쪽 두 면에만
                E.text("white", "B2", 0.32, (x + dx, y + dy, 0.62), face=face, depth=0.004)
            # 보 (천장 아래)
        E.P.box("conc", (x, (Y0 + Y1) / 2, H - 0.3), (0.5, Y1 - Y0, 0.6))
    for y in (-6.0, 2.0, 10.0, 18.0, 26.0, 34.0):
        E.P.box("conc", (0, y, H - 0.3), (X1 - X0, 0.5, 0.6))
    # 주차 칸 선 (양쪽 줄: 차는 x=±10.75 와 ±18.6 에 가로로)
    for side in (-1, 1):
        for y in np.arange(-12.0, 39.0, 2.5):
            E.P.box("line", (side * 10.75, y, 0.004), (4.6, 0.1, 0.008))
            E.P.box("line", (side * 18.6, y, 0.004), (4.6, 0.1, 0.008))
    for y in np.arange(-10.0, 38.0, 6.0):   # 진행 방향 화살표 (노랑)
        E.P.box("yellow", (0, y, 0.004), (0.18, 1.6, 0.008))
        for s in (-1, 1):
            p = V((0, y + 0.9, 0.004))
            before = len(E.P._bm("yellow").verts)
            E.P.box("yellow", (s * 0.3, y + 0.62, 0.004), (0.7, 0.18, 0.008))
            bm = E.P._bm("yellow"); bm.verts.ensure_lookup_table()
            for v in bm.verts[before:]:
                d = v.co - V((0, y + 0.62, 0.004))
                v.co = V((0, y + 0.62, 0.004)) + Quaternion((0, 0, 1), s * 0.7) @ d
    # 배관 (천장)
    for x, r, k in ((-3.2, 0.09, "pipe"), (-2.9, 0.06, "pipered"), (3.4, 0.12, "pipe"), (11, 0.08, "pipe"), (-11, 0.1, "pipered")):
        E.P.cap(k, (x, Y0, H - 0.75), (x, Y1, H - 0.75), r, r, 12, ends=False)
    E.P.box("pipe", (8.5, (Y0 + Y1) / 2, H - 0.85), (0.9, Y1 - Y0, 0.4))   # 환기 덕트
    # 형광등
    for y in np.arange(-10.0, 38.0, 4.0):
        for x in (-1.6, 1.6, -10.75, 10.75, -18.6, 18.6):
            fluorescent(E, (x, y, H - 0.06), 1.2, on=random.Random(int(y * 7 + x)).random() > 0.2)
    # 차
    rnd = random.Random(9)
    cols = [(0.6, 0.6, 0.62), (0.05, 0.05, 0.06), (0.8, 0.8, 0.8), (0.12, 0.18, 0.4), (0.45, 0.05, 0.05), (0.3, 0.32, 0.3)]
    for side in (-1, 1):
        for y in np.arange(-11.0, 38.0, 2.5):
            if rnd.random() < 0.35:
                continue
            for xc in (10.75, 18.6):
                if xc == 10.75 and abs(y) < 4.5 and False:
                    continue
                if rnd.random() < 0.3:
                    continue
                car(E, (side * xc, y + 1.25, 0), 0 if side > 0 else math.pi, rnd.choice(cols), rnd)
    # 출구 표시 (앞쪽 끝)
    E.P.box("exitg", (0, Y1 - 0.1, 2.3), (1.2, 0.08, 0.35))
    E.text("dark", "출 구", 0.2, (0, Y1 - 0.15, 2.3), depth=0.003)
    return E.build("Parking")


# ---------------------------------------------------------------- 3. 한밤의 옥상
def building(E, x0, y0, w, d, h):
    """주변 아파트 동 (창문 빛 텍스처)."""
    bm = E.P._bm("bldg")
    ps = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + d), (x0, y0 + d)]
    for i in range(4):
        a, b2 = ps[i], ps[(i + 1) % 4]
        E.wall("bldg", a, b2, -30, h, flip=True)
    E.floor("roofdark", x0, x0 + w, y0, y0 + d, h)
    E.P.box("roofdark", (x0 + w / 2, y0 + d / 2, h + 1.2), (min(6, w * 0.5), min(4, d * 0.6), 2.4))


def roof():
    E = Env(); base_mats(E)
    E.tmat("floor", "GhUrethaneTile"); E.tmat("conc", "GhConcreteTile"); E.tmat("wall", "GhWallTile")
    E.P.mats["bldg"] = None
    m = bpy.data.materials.new("M_Bldg")
    nt = m.node_tree; N, L = nt.nodes, nt.links
    bsdf = [n for n in N if n.type == "BSDF_PRINCIPLED"][0]
    im = bpy.data.images.load(window_image(), check_existing=True)
    tn = N.new("ShaderNodeTexImage"); tn.image = im
    L.new(tn.outputs["Color"], bsdf.inputs["Base Color"])
    L.new(tn.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 2.0
    bsdf.inputs["Roughness"].default_value = 0.8
    E.P.mats["bldg"] = m; E.P.blob["bldg"] = False; E.P.bms["bldg"] = bmesh.new()
    E.pmat("roofdark", (0.03, 0.035, 0.04), 0.9)
    E.pmat("tank", (0.7, 0.74, 0.76), 0.35, metal=0.7)
    E.pmat("rope", (0.8, 0.8, 0.75), 0.7)
    E.pmat("cloth1", (0.9, 0.88, 0.82), 0.8)
    E.pmat("cloth2", (0.55, 0.7, 0.9), 0.8)
    E.pmat("cloth3", (0.95, 0.6, 0.65), 0.8)
    E.pmat("jar", (0.16, 0.08, 0.04), 0.22)
    E.pmat("stone", (0.4, 0.39, 0.37), 0.85)
    E.pmat("bulb", (1, 0.85, 0.55), 0.3, emit=((1, 0.8, 0.5), 8.0))
    E.pmat("redlamp", (1, 0.1, 0.05), 0.3, emit=((1, 0.1, 0.05), 6.0))
    E.pmat("mount", (0.015, 0.02, 0.035), 0.9)
    X0, X1, Y0, Y1 = -11.0, 11.0, -9.0, 13.0
    E.floor("floor", X0, X1, Y0, Y1)
    # 난간벽 (안쪽·바깥·윗면)
    PH, PT = 1.1, 0.2
    ring = [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)]
    for i in range(4):
        a, b2 = V(ring[i] + (0,)), V(ring[(i + 1) % 4] + (0,))
        d = (b2 - a).normalized(); n = V((-d.y, d.x, 0))
        E.wall("wall", a.xy, b2.xy, 0, PH)                       # 안쪽 (앞 = 왼쪽 = 안)
        ao, bo = a - n * PT, b2 - n * PT
        E.wall("wall", bo.xy, ao.xy, -30, PH)                    # 바깥 (아래까지 내려 건물 벽)
        E.quad("conc", [(a.x, a.y, PH), (ao.x, ao.y, PH), (bo.x, bo.y, PH), (b2.x, b2.y, PH)])
    # 계단실 (오른쪽 앞) + 문 + 등
    sx0, sx1, sy0, sy1, sh = 5.5, 9.5, 7.5, 12.8, 2.9
    for a, b2 in (((sx0, sy0), (sx1, sy0)), ((sx1, sy0), (sx1, sy1)), ((sx1, sy1), (sx0, sy1)), ((sx0, sy1), (sx0, sy0))):
        E.wall("wall", a, b2, 0, sh, flip=True)
    E.floor("conc", sx0 - 0.1, sx1 + 0.1, sy0 - 0.1, sy1 + 0.1, sh)
    E.P.box("dark", (sx0 - 0.03, 9.6, 1.05), (0.05, 0.95, 2.1))
    E.P.box("bulb", (sx0 - 0.08, 9.6, 2.4), (0.08, 0.12, 0.12))
    E.P.box("exitg", (sx0 - 0.04, 9.6, 2.22), (0.03, 0.5, 0.16))
    # 물탱크 (왼쪽 앞, 패널 무늬) + 받침 + 사다리
    tx0, tx1, ty0, ty1 = -9.6, -5.6, 7.4, 11.4
    E.P.box("steel", ((tx0 + tx1) / 2, (ty0 + ty1) / 2, 0.3), (tx1 - tx0 + 0.3, ty1 - ty0 + 0.3, 0.6))
    E.P.box("tank", ((tx0 + tx1) / 2, (ty0 + ty1) / 2, 1.85), (tx1 - tx0, ty1 - ty0, 2.5), 0.03)
    for i in range(1, 4):
        E.P.box("steel", (tx0 + i, ty0 - 0.01, 1.85), (0.04, 0.03, 2.5))
        E.P.box("steel", (tx1 + 0.01, ty0 + i, 1.85), (0.03, 0.04, 2.5))
    for z in (1.0, 1.85, 2.7):
        E.P.box("steel", ((tx0 + tx1) / 2, ty0 - 0.01, z), (tx1 - tx0, 0.03, 0.04))
        E.P.box("steel", (tx1 + 0.01, (ty0 + ty1) / 2, z), (0.03, ty1 - ty0, 0.04))
    for s in (-0.22, 0.22):
        E.P.cap("steel", (tx1 + 0.35, 9.4 + s, 0), (tx1 + 0.35, 9.4 + s, 3.2), 0.02, 0.02, 8, ends=False)
    for z in np.arange(0.3, 3.2, 0.3):
        E.P.cap("steel", (tx1 + 0.35, 9.18, z), (tx1 + 0.35, 9.62, z), 0.015, 0.015, 6, ends=False)
    # 장독대 (왼쪽 뒤)
    E.P.box("stone", (-8.5, -5.5, 0.15), (3.0, 1.8, 0.3), 0.02)
    rnd = random.Random(4)
    for i in range(7):
        x, y = -9.6 + (i % 4) * 0.72, -6.0 + (i // 4) * 0.85
        s = rnd.uniform(0.7, 1.0)
        prof = [(0.0, 0.3), (0.2 * s, 0.3), (0.33 * s, 0.3 + 0.18 * s), (0.38 * s, 0.3 + 0.36 * s), (0.31 * s, 0.3 + 0.6 * s), (0.21 * s, 0.3 + 0.7 * s), (0.24 * s, 0.3 + 0.75 * s), (0.0, 0.3 + 0.8 * s)]
        E.P.lathe("jar", prof, 28, c=(x, y, 0))
    # 빨랫줄 + 빨래 (오른쪽)
    for y in (-6.0, 2.5):
        E.P.cap("steel", (7.6, y, 0), (7.6, y, 2.0), 0.03, 0.03, 10, ends=False)
    E.P.cap("rope", (7.6, -6.0, 1.95), (7.6, 2.5, 1.95), 0.008, 0.008, 6, ends=False)
    for i, (y, w, h, k) in enumerate(((-4.8, 1.3, 1.0, "cloth1"), (-3.2, 0.6, 0.55, "cloth3"), (-2.0, 1.2, 0.95, "cloth2"), (-0.4, 0.7, 0.6, "cloth1"), (1.0, 1.0, 0.8, "cloth3"))):
        bm = E.P._bm(k)
        n = 8
        rows = []
        for r in range(n + 1):
            row = []
            for cidx in range(n + 1):
                yy = y - w / 2 + w * cidx / n
                zz = 1.95 - h * r / n
                xx = 7.6 + 0.05 * math.sin(cidx / n * math.pi * 2 + i) * (r / n)
                row.append(bm.verts.new((xx, yy, zz)))
            rows.append(row)
        for r in range(n):
            for cidx in range(n):
                bm.faces.new((rows[r][cidx], rows[r][cidx + 1], rows[r + 1][cidx + 1], rows[r + 1][cidx]))
    # 실외기 몇 대, 환기구, 안테나, 위성 안테나
    for x, y in ((-3.5, 11.9), (-2.6, 11.9), (2.4, 11.9)):
        E.P.box("tank", (x, y, 0.3), (0.8, 0.3, 0.6), 0.01)
        E.P.ell("dark", (x - 0.1, y - 0.15, 0.3), (0.22, 0.01, 0.22), 18, 6)
    for x, y in ((0.5, -7.5), (-4.0, 6.0), (4.0, -8.0)):
        E.P.cap("steel", (x, y, 0), (x, y, 0.8), 0.07, 0.07, 12, ends=False)
        E.P.ell("steel", (x, y, 0.85), (0.16, 0.16, 0.07), 14, 8)
    E.P.cap("steel", (9.8, -8.0, 0), (9.8, -8.0, 4.5), 0.04, 0.03, 8, ends=False)
    E.P.box("redlamp", (9.8, -8.0, 4.55), (0.1, 0.1, 0.1))
    for z in (2.5, 3.3, 4.0):
        E.P.cap("steel", (9.3, -8.0, z), (10.3, -8.0, z), 0.015, 0.015, 6, ends=False)
    E.P.ell("white", (-10.2, 3.5, 1.6), (0.05, 0.4, 0.4), 20, 10)
    E.P.cap("steel", (-10.3, 3.5, 0), (-10.3, 3.5, 1.5), 0.03, 0.03, 8, ends=False)
    # 둘레 아파트 동들 (멀리) + 산 능선
    rnd = random.Random(11)
    for ang in np.arange(-150.0, 151.0, 12.0):
        if abs(ang) > 140:
            continue
        a = math.radians(ang)
        dist = rnd.uniform(38, 70)
        cx, cy = math.sin(a) * dist, math.cos(a) * dist
        w, d = rnd.uniform(14, 30), rnd.uniform(9, 12)
        h = rnd.choice([30, 36, 42, 48]) - 25
        building(E, cx - w / 2, cy - d / 2, w, d, h)
    pts = []
    for ang in np.arange(-180, 181, 6):
        a = math.radians(ang)
        r = 190
        z = 18 + 14 * math.sin(a * 3 + 1) + 7 * math.sin(a * 7)
        pts.append((math.sin(a) * r, math.cos(a) * r, z))
    bm = E.P._bm("mount")
    vs = [(bm.verts.new((p[0], p[1], -30)), bm.verts.new(p)) for p in pts]
    for i in range(len(vs) - 1):
        bm.faces.new((vs[i][0], vs[i + 1][0], vs[i + 1][1], vs[i][1]))
    E.pmat("moon", (1, 0.96, 0.8), 0.3, emit=((1, 0.95, 0.75), 5.0))
    E.P.ell("moon", (-12, 150, 60), (5, 0.5, 5), 32, 16)
    objs = E.build("Roof")
    for ob in objs:          # 아파트 벽: 창문 그림 한 장 = 가로 12m × 16층(48m)
        if ob.name.endswith("_bldg"):
            me = ob.data
            uvl = me.uv_layers.new(name="UVMap")
            for poly in me.polygons:
                n = poly.normal
                for li in poly.loop_indices:
                    co = me.vertices[me.loops[li].vertex_index].co
                    along = co.y * (1 if n.x > 0 else -1) if abs(n.x) > abs(n.y) else co.x * (-1 if n.y > 0 else 1)
                    uvl.data[li].uv = (along / 12.0, co.z / 48.0)
    return objs


def main():
    if not os.environ.get("TK_SKIPTEX"):
        for n, s, f in TILES:
            if os.environ.get("TK_RETEX") or not os.path.exists(os.path.join(bb.TEX, f"T_{n}_BC.png")):
                print("TILE", bb.bake_tile(n, s, f, 1024, 8, bump_dist=0.004))
    for name, fn in (("env_hall.glb", hall), ("env_parking.glb", parking), ("env_roof.glb", roof)):
        tk.reset()
        objs = fn()
        bpy.context.view_layer.update()
        print("EXPORT", bb.export_glb(objs, name))
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bb.TEX, name.replace(".glb", ".blend")))


main()
