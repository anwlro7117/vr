"""장비: 공(빨간 실밥)·나무 배트(그립 테이프)·야수 글러브·포수 미트 → ballpark/gear.glb

실행: blender -b --factory-startup --python-exit-code 1 -P build_gear.py
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector, kdtree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bb_common as bb  # noqa: E402
tk = bb.tk
BR = 0.12   # 게임 공 반지름


# ---------------------------------------------------------------- 공: 실밥 그림을 구 투영 이미지로 만든다
def seam_images(W=1024, H=512):
    a, b = 0.72, 0.28
    n = 4000
    pts = []
    for i in range(n):
        t = bb.TAU * i / n
        pts.append(Vector((a * math.cos(t) + b * math.cos(3 * t), a * math.sin(t) - b * math.sin(3 * t), 2 * math.sqrt(a * b) * math.sin(2 * t))))
    arcl = [0.0]
    for i in range(1, n):
        arcl.append(arcl[-1] + (pts[i] - pts[i - 1]).length)
    Ltot = arcl[-1] + (pts[0] - pts[-1]).length
    kd = kdtree.KDTree(n)
    for i, p in enumerate(pts):
        kd.insert(p, i)
    kd.balance()
    col = np.zeros((H, W, 4), np.float32)
    hgt = np.zeros((H, W), np.float32)
    nst = 216
    sp = Ltot / nst
    for j in range(H):
        v = (j + 0.5) / H
        th = math.pi * (1 - v)
        z = math.cos(th); r = math.sin(th)
        for i in range(W):
            u = (i + 0.5) / W
            ph = math.pi * (1 - 2 * u)
            p = Vector((r * math.sin(ph), r * math.cos(ph), z))
            co, k, d = kd.find(p)
            if d > 0.16:
                continue
            T = (pts[(k + 1) % n] - pts[k - 1]).normalized()
            B = co.normalized().cross(T)
            s = (p - co).dot(B)
            al = arcl[k] + (p - co).dot(T)
            m = abs(s)
            red = 0.0
            hh = 0.0
            if m < 0.014:
                hh = -1.0 + m / 0.014 * 0.6
            elif m < 0.105:
                kk = round((al - 0.55 * m) / sp)
                dd = abs(al - 0.55 * m - kk * sp)
                w = 0.0105
                if dd < w:
                    red = 1.0
                    hh = 0.6 * (1 - (dd / w) ** 2)
                elif m < 0.03:
                    hh = -0.3
            col[j, i, 0] = red
            hgt[j, i] = hh
    col[..., 1] = (hgt + 1) * 0.5
    col[..., 3] = 1
    im = bpy.data.images.new("T_BallSeam", W, H, alpha=False, is_data=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(col.ravel())
    im.filepath_raw = os.path.join(bb.TEX, "T_BallSeam.png")
    im.file_format = "PNG"
    im.save()
    return im


def _kind_ball(b, P, co, ao, edge):
    tn = b.n("ShaderNodeTexImage", projection="SPHERE", interpolation="Cubic")
    tn.image = P["img"]
    b.l(b.mapping(co, (1, 1, 1), (0.5, 0.5, 0.5)), tn.inputs["Vector"])   # 구 투영은 0.5 가 중심
    sep = b.n("ShaderNodeSeparateColor"); b.l(tn.outputs["Color"], sep.inputs[0])
    red, hgt = sep.outputs[0], sep.outputs[1]
    n1 = b.noise(co, 60, 4, 0.6)
    n2 = b.noise(co, 8, 4, 0.6)
    c = b.mix(b.mr(n1, 0.35, 0.7, 0, 1), (0.74, 0.72, 0.66), (0.83, 0.82, 0.77))
    c = b.mix(b.math("MULTIPLY", b.mr(n2, 0.5, 0.75, 0, 1), 0.3), c, (0.6, 0.55, 0.46))
    c = b.mix(b.math("MULTIPLY", b.mr(hgt, 0.5, 0.2, 0, 1), 0.5), c, (0.45, 0.4, 0.33))
    c = b.mix(red, c, (0.55, 0.02, 0.02))
    h = b.math("ADD", b.math("MULTIPLY", hgt, 1.0), b.math("MULTIPLY", n1, 0.04))
    return dict(col=c, rough=b.fmix(red, b.mr(n1, 0.3, 0.7, 0.45, 0.6), 0.75), metal=0.0, h=h, hs=0.12)


def build_ball():
    bpy.ops.mesh.primitive_uv_sphere_add(segments=36, ring_count=18, radius=BR)
    ob = bpy.context.active_object
    ob.name = "Ball"
    for p in ob.data.polygons:
        p.use_smooth = True
    img = seam_images()
    tk.KINDS["ball"] = _kind_ball
    m = tk.proc_mat("M_Ball_proc", [("ball", {"img": img})], bevel_r=0.001)
    ob.data.materials.append(m)
    r = tk.finish(ob, "M_Ball", 1024, 16)
    return ob, r


# ---------------------------------------------------------------- 배트: 회전체
def bat_radius(z):
    if z < -0.03:
        return 0.022 + 0.008 * math.sqrt(max(0, 1 - ((z + 0.033) / 0.006) ** 2))
    if z < -0.015:
        f = (z + 0.03) / 0.015
        return 0.03 - 0.0145 * (f * f * (3 - 2 * f))
    if z < 0.34:
        return 0.0155 + 0.0012 * (z + 0.015) / 0.355
    if z < 0.62:
        f = (z - 0.34) / 0.28
        f = f * f * (3 - 2 * f)
        return 0.0167 + (0.0375 - 0.0167) * f
    if z < 0.9:
        return 0.0375 + 0.0012 * (z - 0.62) / 0.28
    f = min(1.0, (z - 0.9) / 0.026)
    return 0.0387 * math.sqrt(max(0.0, 1 - f ** 2.2)) + 0.0005


def build_bat():
    bm = bmesh.new()
    zs = [-0.039 + i * 0.002 for i in range(5)] + [-0.03 + i * 0.005 for i in range(4)] + \
         [-0.012 + i * 0.03 for i in range(13)] + [0.36 + i * 0.02 for i in range(14)] + \
         [0.64 + i * 0.03 for i in range(9)] + [0.9 + i * 0.004 for i in range(7)]
    seg = 20
    rings = []
    for z in zs:
        r = bat_radius(z)
        rings.append([bm.verts.new((r * math.cos(bb.TAU * k / seg), r * math.sin(bb.TAU * k / seg), z)) for k in range(seg)])
    for i in range(len(rings) - 1):
        for k in range(seg):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % seg], rings[i + 1][(k + 1) % seg], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    for f in bm.faces:
        f.smooth = True
    ob = bb.bm_to_obj(bm, "Bat")

    def kind(b, P, co, ao, edge):
        sep = b.n("ShaderNodeSeparateXYZ"); b.l(co, sep.inputs[0])
        z = sep.outputs["Z"]
        grain = b.n("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", wave_profile="SIN")
        grain.inputs["Scale"].default_value = 3.0
        grain.inputs["Distortion"].default_value = 6.0
        grain.inputs["Detail"].default_value = 4.0
        b.l(b.mapping(co, (40, 40, 1.5)), grain.inputs["Vector"])
        fine = b.noise(b.mapping(co, (120, 120, 6)), 4, 4, 0.6)
        wood = b.ramp(b.math("ADD", b.math("MULTIPLY", grain.outputs["Fac"], 0.6), b.math("MULTIPLY", fine, 0.4)),
                      [(0.2, (0.42, 0.25, 0.11)), (0.6, (0.62, 0.42, 0.22)), (0.95, (0.72, 0.53, 0.3))])
        # 배럴은 짙은 갈색 (투톤)
        two = b.mr(z, 0.5, 0.56, 0, 1)
        dark = b.ramp(b.math("ADD", b.math("MULTIPLY", grain.outputs["Fac"], 0.5), b.math("MULTIPLY", fine, 0.5)),
                      [(0.2, (0.06, 0.025, 0.012)), (0.9, (0.16, 0.07, 0.03))])
        c = b.mix(two, wood, dark)
        # 상표 도장 (타원)
        lg = b.math("ADD", b.math("POWER", b.math("DIVIDE", b.math("SUBTRACT", z, 0.6), 0.05), 2.0),
                    b.math("POWER", b.math("DIVIDE", sep.outputs["X"], 0.012), 2.0))
        logo = b.math("MULTIPLY", b.mr(lg, 0.9, 1.0, 1.0, 0.0), b.math("LESS_THAN", sep.outputs["Y"], 0.0))
        c = b.mix(b.math("MULTIPLY", logo, 0.85), c, (0.75, 0.6, 0.15))
        # 손잡이 그립 테이프 (나선)
        grip = b.math("MULTIPLY", b.mr(z, 0.0, 0.01, 0, 1), b.mr(z, 0.29, 0.3, 1, 0))
        ang = b.math("ARCTAN2", sep.outputs["Y"], sep.outputs["X"])
        sp = b.math("SINE", b.math("ADD", b.math("MULTIPLY", z, 260.0), ang))
        wrap = b.mr(sp, 0.75, 0.95, 0, 1)
        c = b.mix(grip, c, b.mix(b.math("MULTIPLY", wrap, 0.7), (0.025, 0.025, 0.028), (0.003, 0.003, 0.004)))
        rough = b.fmix(grip, b.fmix(two, 0.42, 0.28), 0.85)
        h = b.math("ADD", b.math("MULTIPLY", grain.outputs["Fac"], 0.1), b.math("MULTIPLY", b.math("MULTIPLY", grip, wrap), 0.6))
        return dict(col=c, rough=rough, metal=0.0, h=h, hs=0.4)
    tk.KINDS["bat"] = kind
    ob.data.materials.append(tk.proc_mat("M_Bat_proc", [("bat", {})], bevel_r=0.001))
    r = tk.finish(ob, "M_Bat", 1024, 16)
    return ob, r


# ---------------------------------------------------------------- 글러브·미트 (겹친 도형 → 복셀 다시 짜기)
def blob(parts, name, voxel, tris):
    bm = bmesh.new()
    for kind, a in parts:
        tmp = bmesh.new()
        if kind == "E":
            c, r = a
            bmesh.ops.create_uvsphere(tmp, u_segments=24, v_segments=14, radius=1.0)
            for v in tmp.verts:
                v.co = Vector((c[0] + v.co.x * r[0], c[1] + v.co.y * r[1], c[2] + v.co.z * r[2]))
        else:
            p0, p1, r0, r1 = a
            A, B = Vector(p0), Vector(p1)
            d = B - A
            bmesh.ops.create_cone(tmp, cap_ends=True, segments=16, radius1=r0, radius2=r1, depth=d.length)
            q = Vector((0, 0, 1)).rotation_difference(d.normalized())
            for v in tmp.verts:
                v.co = (A + B) / 2 + q @ v.co
            for e in (A, B):
                rr = r0 if e is A else r1
                t2 = bmesh.new()
                bmesh.ops.create_uvsphere(t2, u_segments=16, v_segments=10, radius=rr)
                for v in t2.verts:
                    v.co += e
                me2 = bpy.data.meshes.new("t"); t2.to_mesh(me2); t2.free(); tmp.from_mesh(me2); bpy.data.meshes.remove(me2)
        me = bpy.data.meshes.new("t"); tmp.to_mesh(me); tmp.free(); bm.from_mesh(me); bpy.data.meshes.remove(me)
    ob = bb.bm_to_obj(bm, name)
    md = ob.modifiers.new("rm", "REMESH"); md.mode = "VOXEL"; md.voxel_size = voxel; md.use_smooth_shade = True
    bb.apply_mods(ob)
    n = tk.tris(ob)
    md = ob.modifiers.new("dc", "DECIMATE"); md.ratio = min(1.0, tris / max(1, n))
    bb.apply_mods(ob)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def _kind_leather(b, P, co, ao, edge):
    n1 = b.noise(co, 140, 4, 0.6)
    n2 = b.noise(co, 14, 5, 0.6)
    base, dark, lace = P["base"], P["dark"], P["lace"]
    c = b.mix(b.mr(n2, 0.35, 0.7, 0, 1), base, tuple(x * 1.25 for x in base))
    c = b.mix(b.math("MULTIPLY", b.mr(n1, 0.45, 0.7, 0, 1), 0.3), c, dark)
    c = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, ao), 1.1), c, dark)
    # 가장자리 가죽끈
    c = b.mix(b.math("MULTIPLY", edge, 0.9), c, lace)
    if P.get("rim"):
        cx, cz, r0 = P["rim"]
        sep = b.n("ShaderNodeSeparateXYZ"); b.l(co, sep.inputs[0])
        dx = b.math("SUBTRACT", sep.outputs["X"], cx); dz = b.math("SUBTRACT", sep.outputs["Z"], cz)
        rr = b.math("SQRT", b.math("ADD", b.math("MULTIPLY", dx, dx), b.math("MULTIPLY", dz, dz)))
        ring = b.math("MULTIPLY", b.mr(rr, r0, r0 + 0.01, 0, 1), b.mr(sep.outputs["Y"], 0.03, -0.01, 0, 1))
        loops = b.mr(b.math("SINE", b.math("MULTIPLY", b.math("ARCTAN2", dz, dx), 34.0)), 0.1, 0.5, 0, 1)
        lmask = b.math("MULTIPLY", ring, loops)
        c = b.mix(lmask, c, lace)
        pocket = b.mr(rr, 0.06, 0.03, 0, 1)
        c = b.mix(b.math("MULTIPLY", pocket, b.mr(sep.outputs["Y"], 0.0, -0.02, 0, 1)), c, tuple(x * 1.6 for x in base))
    return dict(col=c, rough=b.mr(n1, 0.3, 0.7, 0.45, 0.65), metal=0.0, h=b.math("ADD", b.math("MULTIPLY", n1, 0.25), b.math("MULTIPLY", edge, 0.6)), hs=0.15)


tk.KINDS["leather"] = _kind_leather


def build_glove():
    """야수 글러브: 넓은 손바닥 + 굵은 손가락 집 4개(끈으로 묶인 듯 붙어 있음) + 큰 엄지 + 그물(웹)."""
    P = [("E", ((0.005, 0, 0.075), (0.07, 0.036, 0.08))), ("E", ((0, 0.006, 0.0), (0.062, 0.042, 0.05))),
         ("C", ((0, 0.004, -0.07), (0, 0.004, -0.01), 0.05, 0.054))]
    for i, x in enumerate((-0.054, -0.019, 0.016, 0.05)):
        L = 0.27 - abs(x - 0.0) * 0.55
        P.append(("C", ((x * 0.9, 0.002, 0.11), (x * 1.18, -0.016, L), 0.025, 0.021)))
    P.append(("C", ((0.06, -0.004, 0.01), (0.122, -0.026, 0.165), 0.027, 0.022)))
    P.append(("E", ((0.09, -0.012, 0.175), (0.042, 0.011, 0.07))))
    P.append(("E", ((0.0, 0.03, 0.06), (0.05, 0.02, 0.05))))
    ob = blob(P, "Glove", 0.0035, 2600)
    for v in ob.data.vertices:
        d = math.hypot(v.co.x - 0.02, (v.co.z - 0.1) * 0.75)
        if v.co.y < -0.008 and d < 0.085:
            v.co.y += 0.026 * (1 - d / 0.085) ** 2
    ob.data.materials.append(tk.proc_mat("M_Glove_proc", [("leather", dict(base=(0.30, 0.13, 0.04), dark=(0.08, 0.03, 0.01), lace=(0.40, 0.21, 0.08)))], bevel_r=0.007))
    return ob, tk.finish(ob, "M_Glove", 1024, 24)


def build_mitt():
    """포수 미트: 둥글고 두툼한 원반 + 테두리 + 엄지 혹 + 깊은 주머니."""
    P = [("E", ((0, 0, 0.11), (0.125, 0.052, 0.135))), ("E", ((0, 0.028, 0.14), (0.1, 0.035, 0.1))),
         ("C", ((0, 0.004, -0.06), (0, 0.004, 0.0), 0.05, 0.056)), ("E", ((0.1, -0.004, 0.035), (0.035, 0.038, 0.06)))]
    ob = blob(P, "Mitt", 0.004, 2400)
    for v in ob.data.vertices:
        d = math.hypot(v.co.x + 0.005, (v.co.z - 0.12))
        if v.co.y < -0.01 and d < 0.095:
            v.co.y += 0.034 * (1 - d / 0.095) ** 2
    ob.data.materials.append(tk.proc_mat("M_Mitt_proc", [("leather", dict(base=(0.05, 0.025, 0.015), dark=(0.012, 0.007, 0.004), lace=(0.36, 0.19, 0.07), rim=(0.0, 0.11, 0.1)))], bevel_r=0.01))
    return ob, tk.finish(ob, "M_Mitt", 1024, 24)


def main():
    tk.reset()
    objs = []
    for fn in (build_ball, build_bat, build_glove, build_mitt):
        for o in objs:
            o.location.x += 3.0   # 굽는 동안 서로 그림자 안 지게 떼어 둔다
        ob, r = fn()
        print(ob.name, tk.tris(ob), r.get("device"))
        objs.append(ob)
    for i, o in enumerate(objs):
        o.location.x = 0.0  # 원점 그대로 (게임이 붙인다)
    print("EXPORT", bb.export_glb(objs, "gear.glb"))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bb.TEX, "gear.blend"))


main()
