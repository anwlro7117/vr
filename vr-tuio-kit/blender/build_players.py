"""선수·심판: 몸(유니폼)·얼굴·모자/헬멧/포수 장비 + 뼈대 → ballpark/player_home.glb, player_catcher.glb, player_away.glb, umpire.glb

뼈는 모두 위(+Z)를 향하게(roll 0) 만들어 glTF 에서 회전이 0 이 되게 한다. 게임 코드가 뼈를 그룹처럼 돌린다.
캐릭터 앞 = -Y(three.js +Z). 오른쪽 = -X.
실행: blender -b --factory-startup --python-exit-code 1 -P build_players.py   (TK_ONLY=home,away 처럼 일부만)
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bb_common as bb  # noqa: E402
tk = bb.tk
FONT = "C:/Windows/Fonts/"

# ---------------------------------------------------------------- 관절 위치
J = {}
for s, n in ((-1, "R"), (1, "L")):
    J["sh" + n] = Vector((s * 0.19, 0.01, 1.44))
    J["el" + n] = Vector((s * 0.235, 0.02, 1.17))
    J["wr" + n] = Vector((s * 0.258, 0.0, 0.935))
    J["hd" + n] = Vector((s * 0.265, -0.005, 0.80))
    J["hp" + n] = Vector((s * 0.095, 0.0, 0.94))
    J["kn" + n] = Vector((s * 0.105, -0.005, 0.52))
    J["an" + n] = Vector((s * 0.11, 0.015, 0.1))
    J["to" + n] = Vector((s * 0.11, -0.15, 0.03))
HC = Vector((0, -0.005, 1.68))   # 머리 중심

BONES = [("Root", (0, 0, 0), None), ("Hips", (0, 0, 0.97), "Root"), ("Torso", (0, 0, 1.08), "Hips"),
         ("Head", (0, 0.005, 1.56), "Torso")]
for n in "RL":
    BONES += [("Arm" + n, J["sh" + n], "Torso"), ("Fore" + n, J["el" + n], "Arm" + n), ("Hand" + n, J["wr" + n], "Fore" + n),
              ("Thigh" + n, J["hp" + n], "Hips"), ("Shin" + n, J["kn" + n], "Thigh" + n), ("Foot" + n, J["an" + n], "Shin" + n)]

SEGS = {"Hips": ((0, 0, 0.88), (0, 0, 1.04), 0.15), "Torso": ((0, 0, 1.1), (0, 0, 1.45), 0.16),
        "Head": ((0, 0, 1.56), (0, 0, 1.8), 0.09)}
for n in "RL":
    SEGS.update({"Arm" + n: (J["sh" + n], J["el" + n], 0.055), "Fore" + n: (J["el" + n], J["wr" + n], 0.042),
                 "Hand" + n: (J["wr" + n], J["hd" + n], 0.035), "Thigh" + n: (J["hp" + n], J["kn" + n], 0.085),
                 "Shin" + n: (J["kn" + n], J["an" + n], 0.055), "Foot" + n: (J["an" + n], J["to" + n], 0.05)})


# ---------------------------------------------------------------- 도형
def add_ell(bm, c, r, u=28, v=16):
    t = bmesh.new()
    bmesh.ops.create_uvsphere(t, u_segments=u, v_segments=v, radius=1.0)
    for vv in t.verts:
        vv.co = Vector((c[0] + vv.co.x * r[0], c[1] + vv.co.y * r[1], c[2] + vv.co.z * r[2]))
    _merge(bm, t)


def add_cap(bm, a, b, r0, r1, seg=20):
    A, B = Vector(a), Vector(b)
    t = bmesh.new()
    d = B - A
    bmesh.ops.create_cone(t, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=d.length)
    q = Vector((0, 0, 1)).rotation_difference(d.normalized())
    for vv in t.verts:
        vv.co = (A + B) / 2 + q @ vv.co
    _merge(bm, t)
    add_ell(bm, A, (r0, r0, r0), 16, 10)
    add_ell(bm, B, (r1, r1, r1), 16, 10)


def _merge(bm, t):
    me = bpy.data.meshes.new("t")
    t.to_mesh(me)
    t.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)


def remesh(ob, voxel, tris):
    md = ob.modifiers.new("rm", "REMESH"); md.mode = "VOXEL"; md.voxel_size = voxel
    bb.apply_mods(ob)
    n = tk.tris(ob)
    md = ob.modifiers.new("dc", "DECIMATE"); md.ratio = min(1.0, tris / max(1, n))
    bb.apply_mods(ob)
    for p in ob.data.polygons:
        p.use_smooth = True
    return ob


def loft(bm, rings, seg=32, ex=2.6):
    t = bmesh.new()
    vs = []
    for z, rx, ry, cy in rings:
        row = []
        for k in range(seg):
            a = bb.TAU * k / seg
            c, si = math.cos(a), math.sin(a)
            x = rx * math.copysign(abs(c) ** (2 / ex), c)
            y = ry * math.copysign(abs(si) ** (2 / ex), si)
            row.append(t.verts.new((x, cy + y, z)))
        vs.append(row)
    for i in range(len(vs) - 1):
        for k in range(seg):
            t.faces.new((vs[i][k], vs[i][(k + 1) % seg], vs[i + 1][(k + 1) % seg], vs[i + 1][k]))
    t.faces.new(list(reversed(vs[0])))
    t.faces.new(vs[-1])
    _merge(bm, t)


def body_mesh(variant):
    bm = bmesh.new()
    E = lambda c, r: add_ell(bm, c, r)
    C = lambda a, b, r0, r1: add_cap(bm, a, b, r0, r1)
    # 몸통: 높이별 단면(초타원)을 이어 붙인 매끈한 통 (z, 반폭, 반두께, 앞뒤 중심)
    loft(bm, [(0.86, 0.10, 0.07, 0.02), (0.9, 0.155, 0.112, 0.02), (0.97, 0.172, 0.12, 0.012), (1.04, 0.17, 0.115, 0.006),
              (1.1, 0.163, 0.11, 0.008), (1.2, 0.166, 0.112, 0.008), (1.3, 0.178, 0.118, 0.006), (1.38, 0.186, 0.118, 0.008),
              (1.44, 0.18, 0.104, 0.012), (1.49, 0.15, 0.088, 0.016), (1.52, 0.1, 0.072, 0.016), (1.54, 0.066, 0.062, 0.014)])
    C((0, 0.014, 1.5), (0, 0.008, 1.62), 0.066, 0.06)  # 목
    for s, n in ((-1, "R"), (1, "L")):
        E((s * 0.17, 0.006, 1.42), (0.062, 0.064, 0.054))                    # 어깨
        C(J["sh" + n], J["el" + n], 0.054, 0.044)                               # 위팔
        C(J["sh" + n], J["sh" + n].lerp(J["el" + n], 0.45), 0.066, 0.062)       # 저지 소매
        C(J["el" + n], J["wr" + n], 0.046, 0.033)                               # 아래팔
        E(J["hd" + n] + Vector((0, 0, 0.06)), (0.028, 0.048, 0.068))           # 손
        C(J["wr" + n] + Vector((0, -0.035, -0.03)), J["wr" + n] + Vector((s * 0.004, -0.058, -0.085)), 0.016, 0.013)  # 엄지
        C(J["hp" + n], J["kn" + n], 0.092, 0.068)                               # 허벅지 (바지)
        if variant.get("long_pants"):
            C(J["kn" + n], J["an" + n] + Vector((0, 0, 0.03)), 0.07, 0.062)     # 긴 바지
        else:
            E(J["kn" + n] + Vector((0, 0.0, -0.06)), (0.072, 0.074, 0.07))     # 무릎 아래 바지 끝
            C(J["kn" + n], J["an" + n], 0.058, 0.04)                            # 정강이 (양말)
            E(J["kn" + n].lerp(J["an" + n], 0.38) + Vector((0, 0.022, 0)), (0.056, 0.062, 0.1))  # 종아리
        E(Vector((J["an" + n].x, -0.045, 0.058)), (0.054, 0.138, 0.058))       # 신발
    ob = bb.bm_to_obj(bm, "Body")
    remesh(ob, 0.0085, 9000)
    for v in ob.data.vertices:
        if v.co.z < 0.006:
            v.co.z = 0.0
    return ob


def head_mesh():
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=26, radius=1.0)
    for v in bm.verts:
        x, y, z = v.co.x * 0.077, v.co.y * 0.095, v.co.z * 0.106
        g = lambda dx, dz, sx, sz: math.exp(-((dx / sx) ** 2 + (dz / sz) ** 2))
        front = max(0.0, -v.co.y)
        s = min(1.0, max(0.0, (-0.02 - z) / 0.09))
        x *= 1 - 0.28 * s * s
        if y < 0:
            y -= 0.006 * s * front
        y += 0.012 * s * max(0.0, v.co.y)       # 턱 뒤쪽 좁게
        y -= 0.03 * g(x, z + 0.012, 0.012, 0.026) * front ** 3        # 코
        y -= 0.006 * g(x, z - 0.036, 0.05, 0.012) * front              # 이마뼈
        y += 0.011 * g(abs(x) - 0.031, z - 0.016, 0.016, 0.011) * front  # 눈 자리
        x += math.copysign(0.004 * g(abs(x) - 0.05, z, 0.02, 0.02) * front, x)  # 광대
        y -= 0.005 * g(x, z + 0.042, 0.02, 0.01) * front               # 입술
        y += 0.002 * g(x, z + 0.043, 0.022, 0.003) * front             # 입 선
        v.co = Vector((x, y, z)) + HC
    for s in (-1, 1):
        t = bmesh.new()
        bmesh.ops.create_uvsphere(t, u_segments=12, v_segments=8, radius=1.0)
        for vv in t.verts:
            vv.co = Vector((s * 0.079 + vv.co.x * 0.011, 0.008 + vv.co.y * 0.021, vv.co.z * 0.031)) + HC
        _merge(bm, t)
    for f in bm.faces:
        f.smooth = True
    return bb.bm_to_obj(bm, "Head")


# ---------------------------------------------------------------- 글씨 그림 (워크벤치로 렌더)
def text_pair(name, text, font, w, h, offset):
    """글씨 그림 2장(안쪽, 테두리 포함)을 같은 틀로 렌더 → (inner, outer) 이미지 (알파 = 글씨)."""
    sc = bpy.data.scenes.new("txt_" + name)
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = text
    cu.font = bpy.data.fonts.load(FONT + font, check_existing=True)
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    ob = bpy.data.objects.new(name, cu)
    sc.collection.objects.link(ob)
    cam = bpy.data.cameras.new("tc"); cam.type = "ORTHO"
    co = bpy.data.objects.new("tc", cam); sc.collection.objects.link(co); sc.camera = co
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "SINGLE"
    sc.display.shading.single_color = (1, 1, 1)
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.image_settings.color_mode = "RGBA"
    out = []
    for i, off in enumerate((offset, 0.0)):
        cu.offset = off
        vl = sc.view_layers[0]
        dg = vl.depsgraph
        dg.update()
        if i == 0:
            me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
            xs = [v.co.x for v in me.vertices]; ys = [v.co.y for v in me.vertices]
            bpy.data.meshes.remove(me)
            dx, dy = max(xs) - min(xs), max(ys) - min(ys)
            co.location = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, 5)
            cam.ortho_scale = 1.04 * (max(dx, dy * w / h) if w >= h else max(dy, dx * h / w))
        p = os.path.join(bb.TEX, f"T_{name}_{'O' if i == 0 else 'I'}.png")
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True, scene=sc.name)
        im = bpy.data.images.load(p, check_existing=False)
        im.colorspace_settings.name = "Non-Color"
        out.append(im)
    return out[1], out[0]


def text_image(name, text, font, w, h):
    return text_pair(name, text, font, w, h, 0.0)[0]


# ---------------------------------------------------------------- 유니폼 재질 (굽기용)
def _cmp(b, s, op, v):
    return b.math(op, s, v)


def decal(b, X, Z, side, img, u0, u1, v0, v1, mirror=False):
    """정면(side=-1) 또는 등(side=1) 사각 영역에 그림 붙이기 → 알파."""
    u = b.math("DIVIDE", b.math("SUBTRACT", b.math("MULTIPLY", X, -1.0 if mirror else 1.0), u0), u1 - u0)
    v = b.math("DIVIDE", b.math("SUBTRACT", Z, v0), v1 - v0)
    cmb = b.n("ShaderNodeCombineXYZ"); b.l(u, cmb.inputs[0]); b.l(v, cmb.inputs[1])
    tn = b.n("ShaderNodeTexImage", extension="CLIP", interpolation="Cubic"); tn.image = img
    b.l(cmb.outputs[0], tn.inputs["Vector"])
    return tn.outputs["Alpha"]


def uniform_kind(V):
    def kind(b, P, co, ao, edge):
        sep = b.n("ShaderNodeSeparateXYZ"); b.l(co, sep.inputs[0])
        X, Y, Z = sep.outputs["X"], sep.outputs["Y"], sep.outputs["Z"]
        gn = b.n("ShaderNodeNewGeometry")
        nsep = b.n("ShaderNodeSeparateXYZ"); b.l(gn.outputs["Normal"], nsep.inputs[0])
        NX = nsep.outputs["X"]
        ax = b.math("ABSOLUTE", X)
        arm = b.math("MULTIPLY", _cmp(b, ax, "GREATER_THAN", 0.205), _cmp(b, Z, "LESS_THAN", 1.40))
        body = b.math("SUBTRACT", 1.0, arm)
        hand = b.math("MULTIPLY", arm, _cmp(b, Z, "LESS_THAN", 0.945))
        under = b.math("MULTIPLY", arm, b.math("MULTIPLY", _cmp(b, Z, "GREATER_THAN", 0.945), _cmp(b, Z, "LESS_THAN", 1.31)))
        cuff = b.math("MULTIPLY", arm, b.math("MULTIPLY", _cmp(b, Z, "GREATER_THAN", 1.31), _cmp(b, Z, "LESS_THAN", 1.327)))
        shoe = _cmp(b, Z, "LESS_THAN", 0.118)
        sock_top = 0.118 if V.get("long_pants") else 0.44
        sock = b.math("MULTIPLY", body, b.math("MULTIPLY", _cmp(b, Z, "GREATER_THAN", 0.118), _cmp(b, Z, "LESS_THAN", sock_top)))
        belt = b.math("MULTIPLY", body, b.math("MULTIPLY", _cmp(b, Z, "GREATER_THAN", 1.035), _cmp(b, Z, "LESS_THAN", 1.075)))
        pants = b.math("MULTIPLY", body, b.math("MULTIPLY", _cmp(b, Z, "GREATER_THAN", sock_top), _cmp(b, Z, "LESS_THAN", 1.035)))
        neck = b.math("MULTIPLY", body, _cmp(b, Z, "GREATER_THAN", 1.545))
        collar = b.math("MULTIPLY", body, b.math("MULTIPLY", _cmp(b, Z, "GREATER_THAN", 1.515), _cmp(b, Z, "LESS_THAN", 1.545)))
        fab = b.noise(co, 300, 3, 0.5)
        folds = b.noise(b.mapping(co, (4, 4, 1.4)), 6, 4, 0.6)
        jc = V["jersey"]
        c = b.mix(b.math("MULTIPLY", b.mr(folds, 0.35, 0.7, 0, 1), 0.25), jc, tuple(x * 0.72 for x in jc))
        if V.get("pin"):
            legm = b.math("MULTIPLY", body, _cmp(b, Z, "LESS_THAN", 0.93))
            cx = b.math("MULTIPLY", b.math("SIGN", X), b.math("ADD", b.math("MULTIPLY", legm, 0.1), b.math("MULTIPLY", arm, 0.215)))
            th = b.math("ARCTAN2", b.math("SUBTRACT", X, cx), Y)
            kk = b.math("SUBTRACT", b.math("SUBTRACT", 38.0, b.math("MULTIPLY", legm, 19.0)), b.math("MULTIPLY", arm, 23.0))
            pin = b.mr(b.math("SINE", b.math("MULTIPLY", th, kk)), 0.93, 0.975, 0, 1)
            c = b.mix(b.math("MULTIPLY", pin, b.math("SUBTRACT", 1.0, b.math("ADD", hand, under))), c, V["pin"])
        # 단추 줄
        plk = b.math("MULTIPLY", b.math("MULTIPLY", _cmp(b, ax, "LESS_THAN", 0.011), _cmp(b, Y, "LESS_THAN", 0.0)),
                     b.math("MULTIPLY", _cmp(b, Z, "GREATER_THAN", 1.08), _cmp(b, Z, "LESS_THAN", 1.5)))
        btn = b.mr(b.math("ABSOLUTE", b.math("SINE", b.math("MULTIPLY", Z, 39.0))), 0.0, 0.25, 1, 0)
        c = b.mix(b.math("MULTIPLY", plk, 0.35), c, V["trim"])
        c = b.mix(b.math("MULTIPLY", b.math("MULTIPLY", plk, b.math("MULTIPLY", btn, _cmp(b, ax, "LESS_THAN", 0.006))), 0.9), c, (0.9, 0.9, 0.88))
        # 가슴 글씨 + 등번호 (테두리)
        if V.get("word"):
            front = b.math("MULTIPLY", _cmp(b, Y, "LESS_THAN", -0.02), body)
            a_o = b.math("MULTIPLY", decal(b, X, Z, -1, V["word"][1], -0.16, 0.16, 1.255, 1.375), front)
            a_i = b.math("MULTIPLY", decal(b, X, Z, -1, V["word"][0], -0.16, 0.16, 1.255, 1.375), front)
            c = b.mix(a_o, c, V["out"])
            c = b.mix(a_i, c, V["letter"])
        if V.get("num"):
            back = b.math("MULTIPLY", _cmp(b, Y, "GREATER_THAN", 0.02), body)
            a_o = b.math("MULTIPLY", decal(b, X, Z, 1, V["num"][1], -0.115, 0.115, 1.14, 1.4, mirror=True), back)
            a_i = b.math("MULTIPLY", decal(b, X, Z, 1, V["num"][0], -0.115, 0.115, 1.14, 1.4, mirror=True), back)
            c = b.mix(a_o, c, V["out"])
            c = b.mix(a_i, c, V["letter"])
        c = b.mix(collar, c, V["trim"])
        c = b.mix(cuff, c, V["trim"])
        c = b.mix(under, c, V["under"])
        pc = V.get("pants", jc)
        pcol = b.mix(b.math("MULTIPLY", b.mr(folds, 0.35, 0.7, 0, 1), 0.25), pc, tuple(x * 0.72 for x in pc))
        if V.get("pin"):
            pcol = b.mix(b.math("MULTIPLY", pin, 1.0), pcol, V["pin"])
        # 바지 옆줄
        side = b.math("MULTIPLY", _cmp(b, b.math("MULTIPLY", NX, b.math("SIGN", X)), "GREATER_THAN", 0.975), _cmp(b, ax, "GREATER_THAN", 0.11))
        if V.get("stripe"):
            pcol = b.mix(side, pcol, V["trim"])
        c = b.mix(pants, c, pcol)
        c = b.mix(belt, c, V["belt"])
        c = b.mix(sock, c, V["sock"])
        sh = b.mix(b.math("MULTIPLY", _cmp(b, b.math("ABSOLUTE", NX), "GREATER_THAN", 0.7),
                          b.math("MULTIPLY", _cmp(b, Z, "GREATER_THAN", 0.035), _cmp(b, Z, "LESS_THAN", 0.06))), (0.012, 0.012, 0.014), V.get("shoe2", (0.7, 0.7, 0.7)))
        sole = _cmp(b, Z, "LESS_THAN", 0.022)
        sh = b.mix(sole, sh, (0.03, 0.03, 0.03))
        c = b.mix(shoe, c, sh)
        skin = b.mix(b.mr(b.noise(co, 30, 4), 0.3, 0.7, 0, 1), (0.52, 0.31, 0.2), (0.6, 0.38, 0.25))
        c = b.mix(hand, c, V.get("gloves") or skin)
        c = b.mix(neck, c, skin)
        c = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, ao), 0.55), c, (0.02, 0.02, 0.025))
        rough = b.fmix(shoe, b.mr(fab, 0.3, 0.7, 0.62, 0.82), 0.4)
        h = b.math("ADD", b.math("MULTIPLY", fab, 0.25), b.math("MULTIPLY", folds, 0.6))
        h = b.math("MULTIPLY", h, b.math("SUBTRACT", 1.0, b.math("MULTIPLY", b.math("ADD", neck, hand), 0.85)))
        return dict(col=c, rough=rough, metal=0.0, h=h, hs=0.35)
    return kind


def _kind_face(b, P, co, ao, edge):
    sep = b.n("ShaderNodeSeparateXYZ"); b.l(b.mapping(co, (1, 1, 1), tuple(-x for x in HC)), sep.inputs[0])
    X, Y, Z = sep.outputs["X"], sep.outputs["Y"], sep.outputs["Z"]
    ax = b.math("ABSOLUTE", X)
    front = _cmp(b, Y, "LESS_THAN", -0.04)
    n1 = b.noise(co, 40, 4)
    c = b.mix(b.mr(n1, 0.3, 0.7, 0, 1), (0.52, 0.31, 0.2), (0.6, 0.38, 0.26))
    # 볼·코 붉은 기
    cheek = b.math("MULTIPLY", b.mr(b.math("ADD", b.math("POWER", b.math("DIVIDE", b.math("SUBTRACT", ax, 0.045), 0.022), 2.0),
                                           b.math("POWER", b.math("DIVIDE", b.math("ADD", Z, 0.012), 0.02), 2.0)), 0.0, 1.0, 1, 0), front)
    c = b.mix(b.math("MULTIPLY", cheek, 0.25), c, (0.6, 0.25, 0.18))
    # 머리카락 (뒤·옆, 모자 아래)
    hair = b.math("MULTIPLY", _cmp(b, Z, "GREATER_THAN", -0.035), b.math("SUBTRACT", 1.0, b.math("MULTIPLY", _cmp(b, Y, "LESS_THAN", -0.045), _cmp(b, Z, "LESS_THAN", 0.06))))
    hair = b.math("MULTIPLY", hair, b.math("SUBTRACT", 1.0, b.math("MULTIPLY", _cmp(b, ax, "GREATER_THAN", 0.07), b.math("MULTIPLY", _cmp(b, Z, "LESS_THAN", 0.035), _cmp(b, Y, "LESS_THAN", 0.02)))))
    c = b.mix(hair, c, b.mix(b.mr(b.noise(co, 200, 2), 0.3, 0.7, 0, 1), (0.035, 0.022, 0.014), (0.07, 0.045, 0.028)))
    # 눈썹
    brow = b.math("MULTIPLY", front, b.math("MULTIPLY", b.math("MULTIPLY", _cmp(b, ax, "GREATER_THAN", 0.013), _cmp(b, ax, "LESS_THAN", 0.05)),
                                            b.mr(b.math("ABSOLUTE", b.math("SUBTRACT", Z, b.math("ADD", 0.034, b.math("MULTIPLY", b.math("ABSOLUTE", b.math("SUBTRACT", ax, 0.03)), -0.15)))), 0.003, 0.006, 1, 0)))
    c = b.mix(brow, c, (0.025, 0.015, 0.01))
    # 눈 (흰자 + 눈동자)
    ex = b.math("SUBTRACT", ax, 0.031); ez = b.math("SUBTRACT", Z, 0.017)
    eye = b.math("ADD", b.math("POWER", b.math("DIVIDE", ex, 0.0118), 2.0), b.math("POWER", b.math("DIVIDE", ez, 0.0046), 2.0))
    sclera = b.math("MULTIPLY", front, b.mr(eye, 0.85, 1.0, 1, 0))
    iris = b.math("MULTIPLY", sclera, b.mr(b.math("ADD", b.math("POWER", b.math("DIVIDE", b.math("ADD", ex, 0.0015), 0.0052), 2.0),
                                                     b.math("POWER", b.math("DIVIDE", ez, 0.0052), 2.0)), 0.75, 1.0, 1, 0))
    c = b.mix(sclera, c, (0.56, 0.52, 0.48))
    c = b.mix(iris, c, (0.035, 0.02, 0.012))
    lid = b.math("MULTIPLY", b.math("MULTIPLY", front, _cmp(b, ez, "GREATER_THAN", -0.001)), b.mr(eye, 0.95, 1.9, 1, 0))
    c = b.mix(b.math("MULTIPLY", lid, 0.75), c, (0.1, 0.05, 0.035))
    # 입술 + 입 선
    lz = b.math("ADD", Z, 0.042)
    lip = b.math("MULTIPLY", front, b.mr(b.math("ADD", b.math("POWER", b.math("DIVIDE", X, 0.019), 2.0), b.math("POWER", b.math("DIVIDE", lz, 0.0065), 2.0)), 0.6, 1.0, 1, 0))
    c = b.mix(b.math("MULTIPLY", lip, 0.45), c, (0.45, 0.2, 0.16))
    mline = b.math("MULTIPLY", front, b.math("MULTIPLY", b.mr(b.math("ABSOLUTE", lz), 0.0004, 0.0012, 1, 0), _cmp(b, ax, "LESS_THAN", 0.018)))
    c = b.mix(b.math("MULTIPLY", mline, 0.7), c, (0.16, 0.06, 0.05))
    c = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, ao), 0.7), c, (0.12, 0.05, 0.03))
    return dict(col=c, rough=b.fmix(hair, b.mr(n1, 0.3, 0.7, 0.45, 0.6), 0.7), metal=0.0, h=b.math("MULTIPLY", n1, 0.3), hs=0.15)


def _kind_solid(b, P, co, ao, edge):
    n1 = b.noise(co, P.get("ns", 120), 4, 0.6)
    col = P["c"]
    c = b.mix(b.math("MULTIPLY", b.mr(n1, 0.35, 0.7, 0, 1), P.get("var", 0.2)), col, tuple(x * 0.7 for x in col))
    if P.get("logo"):
        img, u0, u1, v0, v1, lc = P["logo"]
        sep = b.n("ShaderNodeSeparateXYZ"); b.l(co, sep.inputs[0])
        a = b.math("MULTIPLY", decal(b, sep.outputs["X"], sep.outputs["Z"], -1, img, u0, u1, v0, v1), _cmp(b, sep.outputs["Y"], "LESS_THAN", HC.y - 0.06))
        c = b.mix(a, c, lc)
    if P.get("vents"):
        sep = b.n("ShaderNodeSeparateXYZ"); b.l(b.mapping(co, (1, 1, 1), tuple(-x for x in HC)), sep.inputs[0])
        vz = b.mr(b.math("ABSOLUTE", b.math("SUBTRACT", sep.outputs["Z"], 0.085)), 0.0, 0.012, 1, 0)
        vx = b.mr(b.math("ABSOLUTE", b.math("SINE", b.math("MULTIPLY", sep.outputs["Y"], 60.0))), 0.6, 0.8, 1, 0)
        c = b.mix(b.math("MULTIPLY", vz, vx), c, (0.01, 0.01, 0.01))
    c = b.mix(b.math("MULTIPLY", edge, P.get("edge", 0.3)), c, tuple(min(1, x * 1.4 + 0.05) for x in col))
    c = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, ao), 0.6), c, (0.01, 0.01, 0.012))
    return dict(col=c, rough=b.mr(n1, 0.3, 0.7, *P.get("r", (0.5, 0.7))), metal=P.get("m", 0.0), h=n1, hs=P.get("bump", 0.2))


tk.KINDS["face"] = _kind_face
tk.KINDS["solid"] = _kind_solid


# ---------------------------------------------------------------- 머리 장비 (모자·헬멧·마스크·보호대)
def shell(g, c, r, cut, mat, front_cut=None, u=32, v=18, thick=0.004):
    """타원 껍질 윗부분 (cut(x,y,z) 가 참인 곳만 남김)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1.0)
    for vv in bm.verts:
        vv.co = Vector((c[0] + vv.co.x * r[0], c[1] + vv.co.y * r[1], c[2] + vv.co.z * r[2]))
    dead = [f for f in bm.faces if not all(cut(*vv.co) for vv in f.verts)]
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    if thick:
        ret = bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=thick)
    for f in bm.faces:
        f.smooth = True
    g.add_bm(bm, blk=0.5, mat=mat, smooth=True)


def brim(g, c, r_in, length, a0, a1, z, droop, mat, seg=20, thick=0.006):
    bm = bmesh.new()
    rows = []
    for i in range(seg + 1):
        a = math.radians(a0 + (a1 - a0) * i / seg)
        d = Vector((math.sin(a), -math.cos(a), 0))
        k = abs(math.sin(a)) ** 2
        p_in = Vector((c[0] + d.x * r_in[0], c[1] + d.y * r_in[1], z))
        L = length * (1 - 0.55 * k)
        p_out = p_in + d * L + Vector((0, 0, -droop * (0.4 + k)))
        rows.append((bm.verts.new(p_in), bm.verts.new(p_out)))
    for i in range(seg):
        bm.faces.new((rows[i][0], rows[i + 1][0], rows[i + 1][1], rows[i][1]))
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=thick)
    for f in bm.faces:
        f.smooth = True
    g.add_bm(bm, blk=0.5, mat=mat, smooth=True)


def tube_bm(g, pts, r, mat, seg=6):
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        a = pts[max(0, i - 1)]; b2 = pts[min(len(pts) - 1, i + 1)]
        d = (Vector(b2) - Vector(a)).normalized()
        up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
        x = d.cross(up).normalized(); y = d.cross(x)
        rings.append([bm.verts.new(Vector(p) + (x * math.cos(bb.TAU * k / seg) + y * math.sin(bb.TAU * k / seg)) * r) for k in range(seg)])
    for i in range(len(rings) - 1):
        for k in range(seg):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % seg], rings[i + 1][(k + 1) % seg], rings[i + 1][k]))
    for f in bm.faces:
        f.smooth = True
    g.add_bm(bm, blk=0.5, mat=mat, smooth=True)


def ell_g(g, c, r, mat, u=20, v=12, cut=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u, v_segments=v, radius=1.0)
    for vv in bm.verts:
        vv.co = Vector((c[0] + vv.co.x * r[0], c[1] + vv.co.y * r[1], c[2] + vv.co.z * r[2]))
    if cut:
        dead = [f for f in bm.faces if not all(cut(*vv.co) for vv in f.verts)]
        bmesh.ops.delete(bm, geom=dead, context="FACES")
    for f in bm.faces:
        f.smooth = True
    g.add_bm(bm, blk=0.5, mat=mat, smooth=True)


def cap_parts(g, mat_crown=0, mat_brim=0, short=False):
    c = HC + Vector((0, 0.004, 0.03))
    shell(g, c, (0.088, 0.104, 0.09), lambda x, y, z: z > HC.z + 0.042 - 0.035 * max(0, (y - HC.y) / 0.1), mat_crown, thick=0.003)
    brim(g, c, (0.085, 0.099), 0.045 if short else 0.072, -78, 78, HC.z + 0.047, 0.014, mat_brim)
    ell_g(g, c + Vector((0, 0, 0.092)), (0.012, 0.012, 0.006), mat_crown, 8, 5)


def helmet_parts(g, mat, flap=True, brim_len=0.05):
    c = HC + Vector((0, 0.008, 0.024))
    shell(g, c, (0.102, 0.121, 0.104),
          lambda x, y, z: (z > HC.z - 0.02 + (0.045 if y < HC.y - 0.04 else 0.0)) or (flap and x > 0.02 and z > HC.z - 0.085 and y > HC.y - 0.06),
          mat, u=36, v=20, thick=0.006)
    brim(g, c, (0.1, 0.118), brim_len, -55, 55, HC.z + 0.068, 0.01, mat, thick=0.007)


def mask_parts(g, mat_bar, mat_pad):
    c = HC + Vector((0, -0.01, -0.01))
    # 얼굴 앞 철망 (가로 4줄 + 세로 2줄)
    for z in (0.045, 0.012, -0.022, -0.058):
        pts = []
        for i in range(13):
            a = math.radians(-70 + 140 * i / 12)
            R = 0.118 - (0.012 if z < -0.04 else 0)
            pts.append((c.x + math.sin(a) * R * 0.85, c.y - math.cos(a) * R, c.z + z))
        tube_bm(g, pts, 0.0045, mat_bar)
    for x in (-0.024, 0.024):
        pts = [(c.x + x, c.y - 0.118 + abs(z) * 0.08, c.z + z) for z in (0.055, 0.02, -0.02, -0.065)]
        tube_bm(g, pts, 0.0045, mat_bar)
    # 테두리 패드
    pts = []
    for i in range(17):
        a = math.radians(-80 + 160 * i / 16)
        pts.append((c.x + math.sin(a) * 0.1, c.y - math.cos(a) * 0.09, c.z + 0.07 * math.cos(a) - 0.075 * (1 - math.cos(a))))
    tube_bm(g, pts, 0.012, mat_pad, 8)


def chest_parts(g, mat, y0=-0.122, ry=0.05):
    ell_g(g, (0, y0, 1.31), (0.175, ry, 0.215), mat, 24, 14, cut=lambda x, y, z: y < y0 + ry * 0.35)
    for s in (-1, 1):
        ell_g(g, (s * 0.165, y0 + 0.04, 1.46), (0.075, 0.07, 0.05), mat, 14, 8, cut=lambda x, y, z: z > 1.44)


def shin_parts(g, mat):
    for n in "RL":
        k, a = J["kn" + n], J["an" + n]
        bm = bmesh.new()
        segs, rows = 12, 10
        grid = []
        for r in range(rows + 1):
            t = r / rows
            p = k.lerp(a + Vector((0, 0, 0.04)), t)
            rad = 0.074 - 0.018 * t
            row = []
            for s in range(segs + 1):
                ang = math.radians(-100 + 200 * s / segs)
                row.append(bm.verts.new(p + Vector((math.sin(ang) * rad, -math.cos(ang) * rad - 0.01, 0))))
            grid.append(row)
        for r in range(rows):
            for s in range(segs):
                bm.faces.new((grid[r][s], grid[r][s + 1], grid[r + 1][s + 1], grid[r + 1][s]))
        bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=0.006)
        for f in bm.faces:
            f.smooth = True
        g.add_bm(bm, blk=0.5, mat=mat, smooth=True)
        ell_g(g, k + Vector((0, -0.045, 0.02)), (0.068, 0.045, 0.075), mat, 16, 10, cut=lambda x, y, z: y < k.y - 0.03)
        ell_g(g, (a.x, -0.09, 0.085), (0.06, 0.07, 0.035), mat, 14, 8, cut=lambda x, y, z: z > 0.06)


# ---------------------------------------------------------------- 뼈대·가중치
def make_rig():
    arm = bpy.data.armatures.new("Rig")
    ob = bpy.data.objects.new("Rig", arm)
    bpy.context.scene.collection.objects.link(ob)
    tk.select_only([ob])
    with bpy.context.temp_override(active_object=ob, object=ob, selected_objects=[ob], selected_editable_objects=[ob]):
        bpy.ops.object.mode_set(mode="EDIT")
        for name, h, p in BONES:
            b = arm.edit_bones.new(name)
            b.head = Vector(h)
            b.tail = Vector(h) + Vector((0, 0, 0.08))
            b.roll = 0.0
            b.use_deform = name != "Root"
            if p:
                b.parent = arm.edit_bones[p]
        bpy.ops.object.mode_set(mode="OBJECT")
    return ob


def seg_d(p, a, b2):
    a, b2 = Vector(a), Vector(b2)
    d = b2 - a
    t = max(0.0, min(1.0, (p - a).dot(d) / d.length_squared))
    return (p - (a + d * t)).length


def skin_auto(ob, rig, tau=0.011):
    for n in SEGS:
        ob.vertex_groups.new(name=n)
    for v in ob.data.vertices:
        p = v.co
        sd = {n: seg_d(p, a, b2) - r for n, (a, b2, r) in SEGS.items()}
        m = min(sd.values())
        ws = sorted(((math.exp(-(s - m) / tau), n) for n, s in sd.items()), reverse=True)[:3]
        tot = sum(w for w, _ in ws)
        for w, n in ws:
            if w / tot > 0.01:
                ob.vertex_groups[n].add([v.index], w / tot, "REPLACE")
    bind(ob, rig)


def skin_rigid(ob, rig, fn):
    """fn(p) → 뼈 이름 (한 뼈에 100%)."""
    names = {}
    for v in ob.data.vertices:
        n = fn(v.co)
        if n not in ob.vertex_groups:
            ob.vertex_groups.new(name=n)
        ob.vertex_groups[n].add([v.index], 1.0, "REPLACE")
    bind(ob, rig)


def bind(ob, rig):
    ob.parent = rig
    md = ob.modifiers.new("Armature", "ARMATURE")
    md.object = rig


# ---------------------------------------------------------------- 변형별 조립
NAVY, RED, WHITE, GRAY = (0.012, 0.02, 0.07), (0.42, 0.02, 0.025), (0.8, 0.8, 0.78), (0.33, 0.33, 0.34)
VARIANTS = {
    "home": dict(jersey=WHITE, pin=NAVY, trim=NAVY, under=NAVY, belt=(0.01, 0.01, 0.015), sock=NAVY,
                 letter=NAVY, out=(0.6, 0.04, 0.04), text=("Rainbows", "segoescb.ttf"), number="17", stripe=False),
    "away": dict(jersey=GRAY, trim=RED, under=RED, belt=(0.01, 0.01, 0.015), sock=RED, letter=RED, out=NAVY,
                 text=("STARS", "ariblk.ttf"), number="23", stripe=True, gloves=(0.75, 0.75, 0.72)),
    "ump": dict(jersey=(0.015, 0.02, 0.045), trim=(0.015, 0.02, 0.045), under=(0.015, 0.02, 0.045), pants=(0.12, 0.12, 0.125),
                belt=(0.008, 0.008, 0.01), sock=(0.01, 0.01, 0.012), long_pants=True, stripe=False),
}


def bake_body(vname, V):
    if V.get("text"):
        t, f = V["text"]
        V["word"] = text_pair(f"Word_{vname}", t, f, 1024, 384, 0.035)
    if V.get("number"):
        V["num"] = text_pair(f"Num_{vname}", V["number"], "ariblk.ttf", 460, 512, 0.045)
    ob = body_mesh(V)
    ob.name = f"Body_{vname}"
    tk.KINDS["uni_" + vname] = uniform_kind(V)
    ob.data.materials.append(tk.proc_mat(f"M_Uni_{vname}_proc", [("uni_" + vname, {})], bevel_r=0.004))
    r = tk.finish(ob, f"M_Body_{vname}", 2048, 24)
    # 피부(손·목)는 따로 이름 붙인 재질 (게임이 피부색을 바꾼다)
    base = ob.data.materials[0]
    skin = base.copy(); skin.name = f"M_Skin_{vname}"
    ob.data.materials.append(skin)
    for p in ob.data.polygons:
        c = p.center
        is_hand = abs(c.x) > 0.205 and c.z < 0.94 and not V.get("gloves")
        is_neck = abs(c.x) < 0.205 and c.z > 1.548
        p.material_index = 1 if (is_hand or is_neck) else 0
    return ob, r


def build_head():
    ob = head_mesh()
    ob.data.materials.append(tk.proc_mat("M_Face_proc", [("face", {})], bevel_r=0.002))
    r = tk.finish(ob, "M_Head", 1024, 24)
    ob.data.materials[0].name = "M_Skin_Head"
    return ob, r


def build_acc(kind):
    g = tk.Geo()
    if kind == "home":
        logo = text_image("CapR", "R", "georgiab.ttf", 256, 256)
        parts = [("solid", dict(c=NAVY, r=(0.6, 0.8), logo=(logo, -0.03, 0.03, HC.z + 0.05, HC.z + 0.105, WHITE))), ("solid", dict(c=NAVY, r=(0.6, 0.8)))]
        cap_parts(g, 0, 1)
    elif kind == "away":
        logo = text_image("HelS", "S", "ariblk.ttf", 256, 256)
        parts = [("solid", dict(c=(0.36, 0.012, 0.015), r=(0.12, 0.2), ns=60, var=0.08, edge=0.5, vents=True,
                                logo=(logo, -0.025, 0.025, HC.z + 0.05, HC.z + 0.1, WHITE)))]
        helmet_parts(g, 0)
    elif kind == "catcher":
        parts = [("solid", dict(c=NAVY, r=(0.18, 0.3), edge=0.1)), ("solid", dict(c=(0.02, 0.02, 0.022), r=(0.3, 0.45), m=0.6)),
                 ("solid", dict(c=(0.01, 0.01, 0.012), r=(0.7, 0.9))), ("solid", dict(c=(0.02, 0.03, 0.08), r=(0.55, 0.75), bump=0.4))]
        helmet_parts(g, 0, flap=False, brim_len=0.0)
        mask_parts(g, 1, 2)
        chest_parts(g, 3)
        shin_parts(g, 0)
    else:   # 심판
        parts = [("solid", dict(c=(0.01, 0.01, 0.012), r=(0.6, 0.8))), ("solid", dict(c=(0.02, 0.02, 0.022), r=(0.3, 0.45), m=0.6)),
                 ("solid", dict(c=(0.015, 0.012, 0.01), r=(0.7, 0.9))), ("solid", dict(c=(0.015, 0.02, 0.045), r=(0.6, 0.8), bump=0.3))]
        cap_parts(g, 0, 0, short=True)
        mask_parts(g, 1, 2)
        chest_parts(g, 3, y0=-0.108, ry=0.04)
    ob = g.obj(f"Acc_{kind}")
    ob.data.materials.append(tk.proc_mat(f"M_Acc_{kind}_proc", parts, bevel_r=0.003))
    r = tk.finish(ob, f"M_Acc_{kind}", 1024, 24)
    return ob, r


def acc_bone(p):
    if p.z > 1.53:
        return "Head"
    if p.z > 1.05:
        return "Torso"
    n = "R" if p.x < 0 else "L"
    return ("Foot" if p.z < 0.1 and p.y < -0.03 else "Shin") + n


def main():
    only = os.environ.get("TK_ONLY", "home,catcher,away,ump").split(",")
    tk.reset()
    # 공용: 머리
    head, r = build_head()
    print("HEAD", tk.tris(head), r.get("device"))
    bodies = {}
    for vn in ("home", "away", "ump"):
        if vn == "home" and not ({"home", "catcher"} & set(only)):
            continue
        if vn != "home" and vn not in only:
            continue
        for o in list(bpy.context.scene.objects):
            o.location.x += 3.0
        ob, r = bake_body(vn, dict(VARIANTS[vn]))
        print("BODY", vn, tk.tris(ob))
        bodies[vn] = ob
    accs = {}
    for k in only:
        for o in list(bpy.context.scene.objects):
            o.location.x += 3.0
        ob, r = build_acc(k)
        print("ACC", k, tk.tris(ob))
        accs[k] = ob
    for o in bpy.context.scene.objects:
        o.location = (0, 0, 0)
    for k in only:
        rig = make_rig()
        bv = {"home": "home", "catcher": "home", "away": "away", "ump": "ump"}[k]
        body = bodies[bv].copy(); body.data = bodies[bv].data.copy(); bpy.context.scene.collection.objects.link(body)
        body.name = "Body"
        hd = head.copy(); hd.data = head.data.copy(); bpy.context.scene.collection.objects.link(hd)
        hd.name = "Head"
        ac = accs[k]
        ac.name = "Gear"
        skin_auto(body, rig)
        skin_rigid(hd, rig, lambda p: "Head")
        skin_rigid(ac, rig, acc_bone)
        fname = {"home": "player_home.glb", "catcher": "player_catcher.glb", "away": "player_away.glb", "ump": "umpire.glb"}[k]
        print("EXPORT", bb.export_glb([rig, body, hd, ac], fname, dict(export_skins=True, export_def_bones=False)))
        for o in (rig, body, hd, ac):
            o.name = o.name + "_done"
        rig.hide_set(True); body.hide_set(True); hd.hide_set(True); ac.hide_set(True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(bb.TEX, "players.blend"))


main()
