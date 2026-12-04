"""유령 잡기 캐릭터: 전래 귀신(도깨비·달걀귀신·구미호·도깨비불·별 도깨비불), 동물 친구 5, 대왕 도깨비, 약점 별
→ ghost/chars.glb (캐릭터마다 노드 하나, 크기 = 반지름 1, 가운데 = 원점, 앞 = 카메라 쪽)

실행: blender -b --factory-startup --python-exit-code 1 -P build_ghost_chars.py
"""
import bpy, math, os, sys
from mathutils import Vector, Quaternion, Euler

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_common as gc  # noqa: E402
bb, tk, V = gc.bb, gc.tk, gc.V
TAU = gc.TAU

INK = (0.012, 0.01, 0.014)


def common(P):
    P.mat("eyew", (0.92, 0.92, 0.9), 0.25)
    P.mat("eyeb", INK, 0.15)
    P.mat("eyeshine", (1, 1, 1), 0.2, emit=((1, 1, 1), 1.5))
    P.mat("blush", (0.95, 0.35, 0.42), 0.6)


def blush(P, x, y, z, r=0.055):
    for s in (-1, 1):
        P.ell("blush", (s * x, y, z), (r, r * 0.25, r * 0.6), 14, 8)


# ---------------------------------------------------------------- 도깨비 (외뿔, 방망이)
def club(P, key, stud, a, b, r_handle=0.035, r_head=0.11):
    A, B = V(a), V(b)
    d = (B - A)
    P.cap(key, A, A + d * 0.45, r_handle, r_handle * 1.2, 12)
    P.cap(key, A + d * 0.4, B, r_handle * 1.5, r_head, 18)
    q = V((0, 0, 1)).rotation_difference(d.normalized())
    for i in range(14):
        t = 0.55 + 0.42 * ((i * 7) % 14) / 14
        ang = i * 2.4
        rr = r_handle * 1.5 + (r_head - r_handle * 1.5) * (t - 0.4) / 0.6
        n = q @ V((math.cos(ang), math.sin(ang), 0))
        p = A + d * t + n * rr * 0.9
        P.cone(stud, p, p + n * 0.05, 0.022, 0.0, 8)


def dokkaebi(name, skin, horn_n=1, scale=1.0, angry=False, crown=False):
    P = gc.Part(); common(P)
    P.mat("skin", skin, 0.42, blob=True)
    P.mat("belly", tuple(min(1, c * 1.25 + 0.12) for c in skin), 0.5, blob=True)
    P.mat("hair", (0.03, 0.03, 0.06), 0.6)
    P.mat("horn", (0.95, 0.82, 0.45), 0.35)
    P.mat("mouth", (0.35, 0.03, 0.05), 0.4)
    P.mat("tooth", (0.97, 0.96, 0.9), 0.25)
    P.mat("pants", (0.95, 0.68, 0.12), 0.55)
    P.mat("stripe", (0.08, 0.05, 0.03), 0.6)
    P.mat("wood", (0.42, 0.24, 0.1), 0.6)
    P.mat("stud", (0.75, 0.72, 0.68), 0.35, metal=0.6)
    # 몸 (머리와 몸이 한 덩어리인 통통한 감자형)
    P.ell("skin", (0, 0, 0.46), (0.36, 0.33, 0.4), fn=lambda p: V((p.x * (1 - 0.12 * max(0, p.z) / 0.4), p.y, p.z)))
    P.ell("belly", (0, -0.2, 0.33), (0.22, 0.14, 0.2))
    for s in (-1, 1):
        P.cap("skin", (s * 0.29, -0.02, 0.48), (s * 0.44, -0.1, 0.3), 0.075, 0.065)     # 팔
        P.ell("skin", (s * 0.46, -0.12, 0.27), (0.085, 0.08, 0.08))                       # 손
        P.cap("skin", (s * 0.14, 0, 0.14), (s * 0.15, -0.02, 0.03), 0.1, 0.09)           # 다리
        P.ell("skin", (s * 0.155, -0.07, 0.0), (0.1, 0.14, 0.055))                         # 발
        P.ell("skin", (s * 0.37, 0.0, 0.6), (0.05, 0.035, 0.07))                           # 귀
    # 호피 반바지 대신 줄무늬 짧은 바지
    prof = [(0.0, 0.055), (0.2, 0.065), (0.27, 0.12), (0.315, 0.19), (0.33, 0.27), (0.0, 0.275)]
    P.lathe("pants", prof)
    def pr(z):
        for (r0, z0), (r1, z1) in zip(prof[1:-1], prof[2:-1]):
            if z0 <= z <= z1:
                return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        return 0.3
    for i in range(11):   # 호랑이 줄무늬 (짧게 휘어진 줄)
        a0 = i * TAU / 11 + 0.3 * (i % 3)
        z0 = 0.13 + 0.09 * ((i * 5) % 3) / 2
        pts = []
        for k in range(5):
            a = a0 + (k - 2) * 0.11
            z = z0 + (k - 2) * 0.018 * (1 if i % 2 else -1)
            r = pr(z) + 0.004
            pts.append((math.cos(a) * r, math.sin(a) * r, z))
        P.tube("stripe", pts, [0.004, 0.012, 0.016, 0.012, 0.004], 8)
    # 머리카락 뾰족뾰족
    for i in range(9):
        a = math.radians(-70 + 140 * i / 8)
        base = V((math.sin(a) * 0.2, math.cos(a) * 0.08 + 0.05, 0.78))
        tip = base + V((math.sin(a) * 0.1, 0.06, 0.1 + 0.03 * (i % 2)))
        P.cone("hair", base, tip, 0.07, 0.0, 10)
    # 뿔
    if horn_n == 1:
        P.cone("horn", (0, -0.02, 0.8), (0, -0.06, 1.02), 0.075, 0.0, 18)
    else:
        for s in (-1, 1):
            P.tube("horn", [(s * 0.17, -0.02, 0.76), (s * 0.24, -0.04, 0.9), (s * 0.23, -0.06, 1.0)], [0.07, 0.045, 0.004], 14)
    # 얼굴
    gc.eyes(P, "eyew", "eyeb", 0, -0.29, 0.56, rx=0.085, rz=0.1, gap=0.125, look=(0, -0.01))
    br = 0.12 if not angry else 0.1
    for s in (-1, 1):
        tilt = -0.04 if angry else 0.025
        P.tube("hair", [(s * 0.05, -0.31, 0.69 + (tilt if angry else 0)), (s * 0.13, -0.315, 0.7 + tilt * 0.3), (s * 0.2, -0.29, 0.69 - (tilt if angry else -0.01))],
               [0.018, 0.026, 0.014], 8)
    P.ell("mouth", (0, -0.3, 0.38), (0.15, 0.06, 0.065), fn=lambda p: V((p.x, p.y, p.z + (abs(p.x) / 0.15) ** 2 * 0.03 if p.z > 0 else p.z)))
    for s in (-1, 1):
        P.cone("tooth", (s * 0.075, -0.345, 0.345), (s * 0.075, -0.35, 0.4), 0.022, 0.0, 10)
    P.ell("skin", (0, -0.335, 0.47), (0.05, 0.04, 0.04))                                  # 코
    blush(P, 0.22, -0.28, 0.45)
    # 방망이 (오른손 = -X)
    club(P, "wood", "stud", (-0.46, -0.16, 0.22), (-0.62, -0.2, 0.78))
    if crown:
        P.mat("gold", (1.0, 0.72, 0.18), 0.25, metal=1.0)
        P.mat("gem", (0.9, 0.05, 0.12), 0.1, emit=((1, 0.1, 0.2), 0.6))
        P.lathe("gold", [(0.0, 0.8), (0.19, 0.8), (0.2, 0.86), (0.0, 0.86)], c=(0, 0.04, 0))
        for i in range(7):
            a = math.radians(-180 + 360 * i / 7)
            P.cone("gold", (math.sin(a) * 0.18, 0.04 + math.cos(a) * 0.18, 0.85), (math.sin(a) * 0.2, 0.04 + math.cos(a) * 0.2, 0.97), 0.045, 0.0, 8)
        P.ell("gem", (0, -0.15, 0.83), (0.035, 0.02, 0.035), 12, 8)
    ob = P.build(name)
    gc.normalize(ob)
    return ob


# ---------------------------------------------------------------- 달걀귀신 (얼굴 없는 달걀)
def egg():
    P = gc.Part(); common(P)
    P.mat("egg", (0.93, 0.95, 1.0), 0.3, emit=((0.6, 0.75, 1.0), 0.25), blob=True)
    P.mat("hair", (0.02, 0.02, 0.03), 0.5)
    P.ell("egg", (0, 0, 0.55), (0.33, 0.3, 0.42), fn=lambda p: V((p.x * (1 - 0.18 * p.z / 0.42), p.y * (1 - 0.18 * p.z / 0.42), p.z)))
    # 아래로 꼬리처럼 흐르는 몸
    P.tube("egg", [(0, 0, 0.3), (0.03, 0.02, 0.15), (0.1, 0.05, 0.03), (0.2, 0.06, -0.02)], [0.24, 0.16, 0.07, 0.01], 18)
    for s in (-1, 1):
        P.tube("egg", [(s * 0.27, -0.05, 0.47), (s * 0.4, -0.1, 0.4), (s * 0.44, -0.14, 0.44)], [0.06, 0.05, 0.04], 12)
    # 앞머리 몇 가닥 (뒤통수에 땋은 머리)
    P.tube("hair", [(0, 0.27, 0.82), (0, 0.33, 0.6), (0.02, 0.3, 0.4), (0.0, 0.26, 0.25)], [0.05, 0.06, 0.05, 0.02], 12)
    P.ell("hair", (0, 0.2, 0.83), (0.12, 0.1, 0.09))
    blush(P, 0.15, -0.27, 0.47, 0.06)
    ob = P.build("G_Egg")
    gc.normalize(ob)
    return ob


# ---------------------------------------------------------------- 구미호 (꼬리 아홉)
def fox():
    P = gc.Part(); common(P)
    P.mat("fur", (0.98, 0.62, 0.22), 0.6, blob=True)
    P.mat("white", (0.98, 0.96, 0.92), 0.6, blob=True)
    P.mat("mark", (0.85, 0.08, 0.12), 0.5)
    P.mat("nose", INK, 0.2)
    P.mat("inner", (0.98, 0.55, 0.6), 0.6)
    P.ell("fur", (0, 0.05, 0.33), (0.19, 0.2, 0.25))                     # 앉은 몸
    P.ell("white", (0, -0.1, 0.36), (0.12, 0.08, 0.16))                   # 가슴 털
    P.ell("fur", (0, -0.04, 0.66), (0.2, 0.18, 0.17))                      # 머리
    P.ell("white", (0, -0.17, 0.6), (0.13, 0.1, 0.09))                     # 볼·주둥이
    P.cap("white", (0, -0.17, 0.6), (0, -0.3, 0.6), 0.07, 0.035)          # 주둥이
    P.ell("nose", (0, -0.335, 0.61), (0.025, 0.02, 0.02), 12, 8)
    for s in (-1, 1):
        P.cone("fur", (s * 0.12, -0.02, 0.74), (s * 0.19, 0.0, 0.95), 0.08, 0.0, 14)       # 귀
        P.cone("inner", (s * 0.12, -0.065, 0.75), (s * 0.18, -0.045, 0.9), 0.05, 0.0, 10)
        P.cap("fur", (s * 0.08, -0.06, 0.2), (s * 0.09, -0.14, 0.04), 0.05, 0.045)          # 앞발
        P.ell("white", (s * 0.09, -0.16, 0.03), (0.05, 0.065, 0.035))
        P.ell("fur", (s * 0.15, 0.05, 0.12), (0.1, 0.14, 0.1))                             # 뒷다리
        # 웃는 눈 (감은 눈 곡선) + 붉은 눈매
        P.tube("nose", [(s * 0.05, -0.195, 0.69), (s * 0.085, -0.205, 0.705), (s * 0.12, -0.19, 0.69)], [0.01, 0.012, 0.01], 8)
        P.tube("mark", [(s * 0.13, -0.17, 0.7), (s * 0.17, -0.14, 0.72), (s * 0.2, -0.1, 0.73)], [0.012, 0.01, 0.003], 8)
    P.ell("mark", (0, -0.2, 0.78), (0.02, 0.01, 0.03), 10, 6)              # 이마 무늬
    # 꼬리 아홉: 뒤에서 부채처럼
    for i in range(9):
        a = math.radians(-75 + 150 * i / 8)
        d = V((math.sin(a), 0.35, math.cos(a))).normalized()
        base = V((0, 0.2, 0.25))
        pts, rs = [], []
        for k in range(9):
            t = k / 8
            p = base + d * (0.62 * t) + V((0, 0.18 * math.sin(t * math.pi), 0)) + V((math.sin(a) * 0.08 * t * t, 0, 0.1 * t * t))
            pts.append(p)
            rs.append(0.045 + 0.075 * math.sin(min(1, t * 1.15) * math.pi * 0.85) + 0.002)
        cut = 6
        P.tube("fur", pts[:cut + 1], rs[:cut + 1], 14)
        P.tube("white", pts[cut:], [rs[cut], rs[cut + 1], 0.004], 14)
    ob = P.build("G_Fox", voxel=0.012)
    gc.normalize(ob)
    return ob


# ---------------------------------------------------------------- 도깨비불·별 도깨비불
def flame(P, key, base_z, r, h, curl=0.12, seg=28, rings=16):
    prof = []
    for i in range(rings + 1):
        t = i / rings
        z = base_z - r + (h + r) * t
        if z < base_z:
            rr = math.sqrt(max(0, r * r - (base_z - z) ** 2))
        else:
            k = (z - base_z) / h
            rr = r * (1 - k) ** 1.4 * (1 + 0.15 * math.sin(k * math.pi))
        prof.append((max(rr, 0.0), z))
    prof[0] = (0.0, prof[0][1])
    prof[-1] = (0.0, prof[-1][1])
    P.lathe(key, prof, seg)
    # 끝을 살짝 휘게
    bm = P._bm(key)
    for v in bm.verts:
        if v.co.z > base_z:
            k = (v.co.z - base_z) / h
            v.co.x += curl * math.sin(k * math.pi * 1.2) * k


def wisp():
    P = gc.Part(); common(P)
    P.mat("flame", (0.35, 0.75, 1.0), 0.3, emit=((0.25, 0.65, 1.0), 2.2))
    P.mat("core", (0.85, 0.97, 1.0), 0.3, emit=((0.75, 0.95, 1.0), 3.0))
    flame(P, "flame", 0.32, 0.3, 0.68)
    flame(P, "core", 0.3, 0.2, 0.42, curl=0.06)
    bm = P._bm("core")
    for v in bm.verts:
        v.co.y += 0.03
    gc.eyes(P, None, "eyeb", 0, -0.27, 0.36, rx=0.06, rz=0.08, gap=0.1, shine="eyeshine")
    P.tube("eyeb", [(-0.05, -0.285, 0.24), (0, -0.3, 0.22), (0.05, -0.285, 0.24)], [0.012, 0.014, 0.012], 8)
    blush(P, 0.17, -0.23, 0.27, 0.045)
    ob = P.build("G_Wisp")
    gc.normalize(ob)
    return ob


def star_spirit(name="G_Star", face=True):
    P = gc.Part()
    P.mat("goldstar", (1.0, 0.8, 0.2), 0.25, emit=((1.0, 0.72, 0.15), 1.6))
    P.star("goldstar", (0, 0, 0.5), 0.5, 0.24, 0.22)
    ob = P.build(name)
    md = ob.modifiers.new("sub", "SUBSURF"); md.levels = 2
    bb.apply_mods(ob)
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    if face:
        F = gc.Part(); common(F)
        gc.eyes(F, None, "eyeb", 0, -0.135, 0.54, rx=0.05, rz=0.065, gap=0.085)
        F.tube("eyeb", [(-0.045, -0.13, 0.44), (0, -0.145, 0.42), (0.045, -0.13, 0.44)], [0.011, 0.013, 0.011], 8)
        blush(F, 0.14, -0.115, 0.46, 0.04)
        fo = F.build(name + "_face")
        # 별 앞면 높이에 맞춰 얼굴을 붙인다
        ys = [v.co.y for v in ob.data.vertices if abs(v.co.x) < 0.05 and abs(v.co.z - 0.5) < 0.05]
        dy = min(ys) + 0.135 if ys else 0.0
        for v in fo.data.vertices:
            v.co.y += dy - 0.004
        ob = bb.join([ob, fo], name)
    gc.normalize(ob)
    return ob


# ---------------------------------------------------------------- 동물 친구
def animal(name, fur, kind):
    P = gc.Part(); common(P)
    P.mat("fur", fur, 0.65, blob=True)
    P.mat("light", tuple(min(1, c * 0.35 + 0.65) for c in fur), 0.65, blob=True)
    P.mat("nose", (0.08, 0.04, 0.04), 0.25)
    P.mat("pink", (0.98, 0.6, 0.65), 0.6)
    P.mat("heart", (0.95, 0.2, 0.38), 0.35, emit=((1, 0.2, 0.4), 0.4))
    if kind == "chick":
        P.mat("beak", (1.0, 0.55, 0.08), 0.4)
        P.ell("fur", (0, 0, 0.45), (0.36, 0.34, 0.4))
        for s in (-1, 1):
            P.ell("fur", (s * 0.34, 0.02, 0.42), (0.07, 0.14, 0.18), rot=Quaternion((0, 1, 0), s * 0.5))     # 날개
            P.cone("beak", (s * 0.08, -0.06, 0.03), (s * 0.08, -0.2, 0.0), 0.05, 0.0, 8)
        P.cone("beak", (0, -0.3, 0.52), (0, -0.42, 0.5), 0.06, 0.0, 14)
        for i in range(3):
            P.cone("fur", (0.02 * (i - 1), 0, 0.82), (0.06 * (i - 1), -0.02, 0.95), 0.03, 0.0, 8)
        gc.eyes(P, None, "eyeb", 0, -0.3, 0.6, rx=0.06, rz=0.07, gap=0.12)
        blush(P, 0.21, -0.27, 0.5, 0.05)
        ob = P.build(name); gc.normalize(ob); return ob
    # 몸 + 머리
    P.ell("fur", (0, 0.03, 0.25), (0.22, 0.2, 0.24))
    P.ell("light", (0, -0.12, 0.24), (0.14, 0.08, 0.15))
    P.ell("fur", (0, -0.02, 0.62), (0.3, 0.27, 0.25))
    for s in (-1, 1):
        P.cap("fur", (s * 0.18, -0.06, 0.34), (s * 0.24, -0.16, 0.22), 0.06, 0.055)       # 팔
        P.ell("fur", (s * 0.12, -0.1, 0.03), (0.08, 0.11, 0.05))                          # 발
    P.ell("light", (0, -0.24, 0.56), (0.11, 0.07, 0.08))                                  # 주둥이
    P.ell("nose", (0, -0.3, 0.59), (0.035, 0.022, 0.025), 12, 8)
    P.tube("nose", [(-0.035, -0.305, 0.53), (0, -0.315, 0.545), (0.035, -0.305, 0.53)], [0.008, 0.009, 0.008], 8)
    gc.eyes(P, None, "eyeb", 0, -0.24, 0.66, rx=0.05, rz=0.065, gap=0.12)
    blush(P, 0.2, -0.23, 0.56, 0.05)
    P.ell("heart", (-0.04, -0.2, 0.27), (0.04, 0.02, 0.04), 12, 8)                        # 가슴 하트
    P.ell("heart", (0.04, -0.2, 0.27), (0.04, 0.02, 0.04), 12, 8)
    P.cone("heart", (0, -0.2, 0.25), (0, -0.2, 0.19), 0.06, 0.0, 12)
    for s in (-1, 1):
        if kind == "rabbit":
            P.ell("fur", (s * 0.1, 0.0, 0.98), (0.07, 0.05, 0.25), rot=Quaternion((0, 1, 0), s * 0.18))
            P.ell("pink", (s * 0.105, -0.035, 0.98), (0.04, 0.02, 0.19), rot=Quaternion((0, 1, 0), s * 0.18))
        elif kind == "cat":
            P.cone("fur", (s * 0.15, -0.02, 0.78), (s * 0.22, 0.0, 0.96), 0.09, 0.0, 14)
            P.cone("pink", (s * 0.15, -0.075, 0.79), (s * 0.21, -0.05, 0.92), 0.055, 0.0, 10)
            for dz in (0.0, -0.025):
                P.cap("nose", (s * 0.11, -0.3, 0.56 + dz), (s * 0.26, -0.27, 0.57 + dz * 2), 0.004, 0.003, 6)
        elif kind == "dog":
            P.ell("light", (s * 0.27, 0.0, 0.58), (0.07, 0.09, 0.17), rot=Quaternion((0, 1, 0), s * 0.35))
        elif kind == "bear":
            P.ell("fur", (s * 0.2, 0.0, 0.84), (0.09, 0.06, 0.09))
            P.ell("light", (s * 0.2, -0.04, 0.84), (0.05, 0.03, 0.05))
    if kind == "cat":
        P.tube("fur", [(0.1, 0.2, 0.1), (0.3, 0.25, 0.2), (0.33, 0.2, 0.45), (0.25, 0.15, 0.55)], [0.05, 0.045, 0.04, 0.03], 12)
    if kind == "dog":
        P.tube("fur", [(0.0, 0.2, 0.15), (0.1, 0.32, 0.3), (0.12, 0.3, 0.42)], [0.05, 0.04, 0.02], 12)
        P.ell("pink", (0, -0.29, 0.49), (0.03, 0.02, 0.04), 12, 8)                     # 혀
    if kind == "rabbit":
        P.ell("light", (0, 0.24, 0.18), (0.08, 0.07, 0.08))
    ob = P.build(name)
    gc.normalize(ob)
    return ob


def main():
    tk.reset()
    made = []
    made.append(dokkaebi("G_Dokkaebi", (0.16, 0.42, 0.92)))
    made.append(dokkaebi("G_DokkaebiG", (0.25, 0.68, 0.3)))
    made.append(egg())
    made.append(fox())
    made.append(wisp())
    made.append(star_spirit())
    made.append(star_spirit("W_Star", face=False))
    for n, col, k in (("F_Rabbit", (0.95, 0.94, 0.92), "rabbit"), ("F_Cat", (0.95, 0.58, 0.22), "cat"),
                      ("F_Dog", (0.85, 0.68, 0.45), "dog"), ("F_Chick", (1.0, 0.85, 0.2), "chick"), ("F_Bear", (0.52, 0.32, 0.18), "bear")):
        made.append(animal(n, col, k))
    made.append(dokkaebi("B_King", (0.85, 0.15, 0.12), horn_n=2, angry=True, crown=True))
    for i, ob in enumerate(made):
        print("CHAR", ob.name, tk.tris(ob), len(ob.data.materials))
    print("EXPORT", bb.export_glb(made, "chars.glb"))
    # 미리보기용 줄 세우기
    for i, ob in enumerate(made):
        ob.location = ((i % 7) * 2.4 - 7.2, 0, -(i // 7) * 2.6)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bb.TEX, "ghost_chars.blend"))


main()
