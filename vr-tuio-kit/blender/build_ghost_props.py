"""유령 잡기 엄폐물(유령이 뒤에 숨는 물건) → ghost/props.glb
게임이 칸마다 높이에 맞춰 쌓는다: 복도(신발장·분리수거함 + 택배 상자), 주차장(드럼통·타이어 + 플라스틱 상자), 옥상(장독대 + 항아리, 받침대 + 실외기)
바닥 가운데 = 원점, 앞 = -Y.  실행: blender -b --factory-startup --python-exit-code 1 -P build_ghost_props.py
"""
import bpy, math, os, sys
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_common as gc  # noqa: E402
bb, tk, V, TAU = gc.bb, gc.tk, gc.V, gc.TAU


def shoe_cab():
    P = gc.Part()
    P.mat("wood", (0.62, 0.45, 0.3), 0.55)
    P.mat("door", (0.82, 0.74, 0.62), 0.45)
    P.mat("dark", (0.06, 0.05, 0.05), 0.7)
    P.mat("metal", (0.75, 0.75, 0.75), 0.3, metal=1.0)
    P.box("dark", (0, 0, 0.04), (0.76, 0.32, 0.08))                       # 받침
    P.box("wood", (0, 0, 0.5), (0.8, 0.36, 0.84), 0.006)                 # 몸통
    P.box("wood", (0, 0, 0.935), (0.83, 0.38, 0.03), 0.006)              # 윗판
    for s in (-1, 1):
        P.box("door", (s * 0.2, -0.183, 0.5), (0.39, 0.012, 0.8), 0.004)
        P.cap("metal", (s * 0.03, -0.2, 0.58), (s * 0.03, -0.2, 0.72), 0.008, 0.008, 8)
    for z in (0.33, 0.62):   # 환기 구멍 줄
        for s in (-1, 1):
            P.box("dark", (s * 0.2, -0.19, z), (0.26, 0.004, 0.012))
    return P.build("P_ShoeCab")


def recycle_bin():
    P = gc.Part()
    P.mat("blue", (0.08, 0.32, 0.72), 0.45)
    P.mat("lid", (0.06, 0.24, 0.55), 0.45)
    P.mat("label", (0.92, 0.92, 0.88), 0.6)
    P.mat("wheel", (0.03, 0.03, 0.03), 0.7)
    # 아래가 살짝 좁은 통
    bm = P._bm("blue")
    P.box("blue", (0, 0, 0.42), (0.68, 0.48, 0.74), 0.02)
    for v in bm.verts:
        k = (v.co.z - 0.05) / 0.74
        v.co.x *= 0.9 + 0.1 * k
        v.co.y *= 0.9 + 0.1 * k
    P.box("lid", (0, 0, 0.82), (0.74, 0.54, 0.06), 0.02)
    P.box("lid", (0, -0.26, 0.79), (0.3, 0.04, 0.03), 0.008)
    P.box("label", (0, -0.235, 0.5), (0.34, 0.01, 0.2), 0.004)
    for s in (-1, 1):
        P.cap("wheel", (s * 0.28, 0.2, 0.06), (s * 0.34, 0.2, 0.06), 0.06, 0.06, 14, ends=False)
    return P.build("P_Bin")


def box(name, w, d, h, col=(0.62, 0.45, 0.27)):
    P = gc.Part()
    P.mat("card", col, 0.8)
    P.mat("tape", (0.8, 0.66, 0.42), 0.35)
    P.mat("label", (0.95, 0.95, 0.93), 0.7)
    P.box("card", (0, 0, h / 2), (w, d, h), 0.008)
    P.box("tape", (0, 0, h + 0.001), (0.07, d + 0.004, 0.004))
    P.box("tape", (0, -d / 2 - 0.001, h - 0.06), (0.07, 0.004, 0.12))
    P.box("label", (w * 0.22, -d / 2 - 0.002, h * 0.45), (w * 0.3, 0.004, h * 0.35))
    return P.build(name)


def drum():
    P = gc.Part()
    P.mat("paint", (0.42, 0.06, 0.05), 0.45, metal=0.5)
    P.mat("rust", (0.25, 0.12, 0.06), 0.85)
    P.lathe("paint", [(0.0, 0.0), (0.29, 0.0), (0.3, 0.02), (0.3, 0.86), (0.29, 0.88), (0.0, 0.88)], 32)
    for z in (0.02, 0.3, 0.58, 0.86):
        P.lathe("rust", [(0.0, z - 0.012), (0.31, z - 0.012), (0.315, z), (0.31, z + 0.012), (0.0, z + 0.012)], 32)
    P.cap("rust", (0.15, 0.05, 0.88), (0.15, 0.05, 0.9), 0.03, 0.03, 12, ends=False)
    return P.build("P_Drum")


def tire():
    P = gc.Part()
    P.mat("rubber", (0.025, 0.025, 0.028), 0.8)
    P.mat("rim", (0.6, 0.6, 0.62), 0.3, metal=1.0)
    prof = []
    for i in range(13):
        a = math.pi * i / 12
        prof.append((0.29 + 0.075 * math.sin(a), 0.11 - 0.11 * math.cos(a)))
    # 안쪽 면
    pts = [(0.2, 0.0)] + prof + [(0.2, 0.22)]
    P.lathe("rubber", [(0.2, 0.22), (0.2, 0.0)] + [(r, z) for r, z in prof] + [(0.2, 0.22)], 40)
    for i in range(10):   # 홈
        z = 0.03 + 0.016 * i
        if 0.07 < z < 0.16:
            P.lathe("rubber", [(0.0, z), (0.368, z), (0.371, z + 0.006), (0.0, z + 0.006)], 40)
    return P.build("P_Tire")


def crate():
    P = gc.Part()
    P.mat("plastic", (0.95, 0.72, 0.08), 0.45)
    P.mat("hole", (0.05, 0.04, 0.02), 0.8)
    P.box("plastic", (0, 0, 0.15), (0.6, 0.42, 0.3), 0.012)
    for s in (-1, 1):
        P.box("hole", (s * 0.301, 0, 0.23), (0.006, 0.14, 0.04), 0.004)
    for i in range(5):
        for j in range(2):
            P.box("hole", (-0.2 + 0.1 * i, -0.211, 0.08 + 0.1 * j), (0.06, 0.004, 0.06))
    return P.build("P_Crate")


def stone_base():
    P = gc.Part()
    P.mat("stone", (0.42, 0.41, 0.39), 0.85)
    P.mat("stone2", (0.33, 0.32, 0.3), 0.85)
    P.box("stone", (0, 0, 0.15), (0.86, 0.62, 0.3), 0.02)
    for i in range(3):
        P.box("stone2", (-0.29 + 0.29 * i, -0.312, 0.15), (0.27, 0.006, 0.26), 0.01)
    return P.build("P_StoneBase")


def jar():
    P = gc.Part()
    P.mat("glaze", (0.16, 0.08, 0.04), 0.22)
    P.mat("lid", (0.2, 0.11, 0.06), 0.3)
    prof = [(0.0, 0.0), (0.2, 0.0), (0.24, 0.04), (0.33, 0.18), (0.385, 0.36), (0.37, 0.48), (0.31, 0.6), (0.22, 0.67), (0.205, 0.7), (0.22, 0.72), (0.0, 0.72)]
    P.lathe("glaze", prof, 40)
    # 뚜껑
    P.lathe("lid", [(0.0, 0.715), (0.25, 0.715), (0.25, 0.73), (0.15, 0.78), (0.05, 0.8), (0.05, 0.83), (0.0, 0.835)], 36)
    return P.build("P_Jar")


def ac_unit():
    P = gc.Part()
    P.mat("case", (0.82, 0.83, 0.8), 0.45, metal=0.3)
    P.mat("grill", (0.1, 0.1, 0.11), 0.6)
    P.mat("fan", (0.25, 0.25, 0.27), 0.5)
    P.box("case", (0, 0, 0.3), (0.8, 0.3, 0.6), 0.012)
    c = V((-0.1, -0.151, 0.3))
    P.ell("fan", c + V((0, 0.03, 0)), (0.22, 0.01, 0.22), 24, 8)
    for r in (0.07, 0.13, 0.19, 0.235):
        pts = [c + V((math.cos(a) * r, -0.004, math.sin(a) * r)) for a in [TAU * k / 32 for k in range(33)]]
        P.tube("grill", pts, [0.005] * len(pts), 6, cap=False)
    for k in range(-2, 3):
        P.cap("grill", c + V((k * 0.09, -0.006, -0.23)), c + V((k * 0.09, -0.006, 0.23)), 0.004, 0.004, 6, ends=False)
    for i in range(10):   # 옆 통풍구
        P.box("grill", (0.27, -0.152, 0.08 + 0.045 * i), (0.16, 0.004, 0.012))
    return P.build("P_AC")


def rack():
    P = gc.Part()
    P.mat("steel", (0.3, 0.3, 0.32), 0.5, metal=0.8)
    w, d, h = 0.84, 0.34, 0.62
    for sx in (-1, 1):
        for sy in (-1, 1):
            P.box("steel", (sx * (w / 2 - 0.02), sy * (d / 2 - 0.02), h / 2), (0.04, 0.04, h))
        P.box("steel", (sx * (w / 2 - 0.02), 0, h - 0.02), (0.04, d, 0.04))
        P.box("steel", (sx * (w / 2 - 0.02), 0, 0.04), (0.04, d, 0.04))
    for sy in (-1, 1):
        P.box("steel", (0, sy * (d / 2 - 0.02), h - 0.02), (w, 0.04, 0.04))
        P.box("steel", (0, sy * (d / 2 - 0.02), 0.04), (w, 0.04, 0.04))
    return P.build("P_Rack")


def main():
    tk.reset()
    made = [shoe_cab(), recycle_bin(), box("P_Box", 0.72, 0.46, 0.38), box("P_BoxS", 0.56, 0.4, 0.3, (0.7, 0.53, 0.33)),
            drum(), tire(), crate(), stone_base(), jar(), ac_unit(), rack()]
    for ob in made:
        d = ob.dimensions
        print("PROP", ob.name, tk.tris(ob), tuple(round(x, 3) for x in d))
    print("EXPORT", bb.export_glb(made, "props.glb"))
    for i, ob in enumerate(made):
        ob.location = ((i % 6) * 1.2 - 3.0, 0, -(i // 6) * 1.3)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bb.TEX, "ghost_props.blend"))


main()
