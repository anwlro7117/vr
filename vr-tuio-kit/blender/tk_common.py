"""신전 탈출 3D 키트 공용 도구 (Blender 5.3, 백그라운드 실행용).

좌표: 블렌더 Z 위, 통로는 +Y 방향으로 뻗음. glTF 내보내면 three.js 에서 -Z 방향이 된다.
재질은 절차적(노이즈) 노드로 만들고 Cycles 로 텍스처(색·ORM·노멀)를 구운 뒤 그 텍스처로 바꿔 내보낸다.
"""
import bpy, bmesh, math, random, os, sys
from mathutils import Vector, Matrix, noise

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
TEX = os.path.join(HERE, "textures")
OUT = os.path.join(KIT, "public", "assets", "temple")
SK = os.path.expanduser("~/.claude/plugins/cache/blender-agent-skills/blender-agent-skills/1.4.1/skills")
sys.path.insert(0, os.path.join(SK, "blender-texture-baking", "scripts"))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    return sc


# ---------------------------------------------------------------- 형상 모으기
class Geo:
    """여러 bmesh 조각을 한 메시로 모은다. 면마다 blk(돌마다 다른 값)·mat(재질 번호) 속성."""

    def __init__(self):
        self.v, self.f, self.blk, self.mat, self.smooth = [], [], [], [], []

    def add_bm(self, bm, blk=None, mat=0, smooth=False):
        bm.verts.index_update()
        off = len(self.v)
        self.v += [tuple(v.co) for v in bm.verts]
        b = random.random() if blk is None else blk
        for f in bm.faces:
            self.f.append([off + v.index for v in f.verts])
            self.blk.append(b)
            self.mat.append(float(mat))
            self.smooth.append(smooth)
        bm.free()

    def obj(self, name, coll=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.validate()
        me.update()
        n = len(me.polygons)
        for k, vals in (("blk", self.blk), ("mat", self.mat)):
            a = me.attributes.new(k, "FLOAT", "FACE")
            a.data.foreach_set("value", vals[:n])
        me.polygons.foreach_set("use_smooth", self.smooth[:n])
        ob = bpy.data.objects.new(name, me)
        (coll or bpy.context.scene.collection).objects.link(ob)
        return ob


def _cull(bm, dirs):
    if not dirs:
        return
    D = {"+x": Vector((1, 0, 0)), "-x": Vector((-1, 0, 0)), "+y": Vector((0, 1, 0)),
         "-y": Vector((0, -1, 0)), "+z": Vector((0, 0, 1)), "-z": Vector((0, 0, -1))}
    bm.normal_update()
    dead = [f for f in bm.faces if any(f.normal.dot(D[d]) > 0.999 for d in dirs)]
    bmesh.ops.delete(bm, geom=dead, context="FACES")


def rough_up(bm, amp, freq=3.0, seed=0.0):
    """꼭짓점을 노이즈로 살짝 흔들어 손으로 깎은 느낌."""
    if amp <= 0:
        return
    o = Vector((seed * 7.31, seed * 3.17, seed * 5.71))
    for v in bm.verts:
        v.co += noise.noise_vector(v.co * freq + o) * amp


def block(g, x0, x1, y0, y1, z0, z1, bev=0.015, seg=2, cull=(), blk=None, mat=0,
          rough=0.006, tilt=0.0, smooth=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector(((v.co.x + .5) * (x1 - x0) + x0, (v.co.y + .5) * (y1 - y0) + y0, (v.co.z + .5) * (z1 - z0) + z0))
    if bev > 0:
        m = min(x1 - x0, y1 - y0, z1 - z0) * 0.45
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bev, m), offset_type="OFFSET",
                        segments=seg, profile=0.5, affect="EDGES", clamp_overlap=True)
    if tilt:
        c = Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        R = (Matrix.Rotation(random.uniform(-tilt, tilt), 4, "X") @ Matrix.Rotation(random.uniform(-tilt, tilt), 4, "Y")
             @ Matrix.Rotation(random.uniform(-tilt, tilt), 4, "Z"))
        for v in bm.verts:
            v.co = c + (R @ (v.co - c))
    rough_up(bm, rough, 4.0, random.random() * 100)
    _cull(bm, cull)
    g.add_bm(bm, blk, mat, smooth)


def cells_to_boxes(rows):
    """'X' 격자(아래 줄이 rows[-1]) → 가로로 이어진 칸 묶음 [(c0, c1, r)]"""
    out = []
    H = len(rows)
    for ri, row in enumerate(rows):
        r = H - 1 - ri
        c = 0
        while c < len(row):
            if row[c] == "X":
                s = c
                while c < len(row) and row[c] == "X":
                    c += 1
                out.append((s, c, r))
            else:
                c += 1
    return out


MEANDER = ["XXXXXXX...",
           "X.....X...",
           "X.XXX.X...",
           "X.X...X...",
           "X.XXXXXXXX"]


# ---------------------------------------------------------------- 재질 (절차적 → 굽기용)
class NB:
    def __init__(self, mat):
        self.nt = mat.node_tree
        self.N, self.L = self.nt.nodes, self.nt.links
        self.x = 0

    def n(self, t, **kw):
        nd = self.N.new(t)
        nd.location = (self.x, 0)
        self.x += 30
        for k, v in kw.items():
            if k in nd.inputs:
                nd.inputs[k].default_value = v
            else:
                setattr(nd, k, v)
        return nd

    def l(self, a, b):
        self.L.new(a, b)

    def math(self, op, a, b=None, clamp=False):
        m = self.n("ShaderNodeMath", operation=op)
        m.use_clamp = clamp
        for i, s in enumerate((a, b)):
            if s is None:
                continue
            if isinstance(s, (int, float)):
                m.inputs[i].default_value = s
            else:
                self.l(s, m.inputs[i])
        return m.outputs[0]

    def mr(self, s, a, b, c, d, interp="LINEAR"):
        m = self.n("ShaderNodeMapRange", interpolation_type=interp)
        m.clamp = True
        self.l(s, m.inputs["Value"])
        for k, v in zip(("From Min", "From Max", "To Min", "To Max"), (a, b, c, d)):
            m.inputs[k].default_value = v
        return m.outputs["Result"]

    def mix(self, fac, a, b, blend="MIX"):
        m = self.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        m.clamp_factor = True
        ins = [i for i in m.inputs if i.type in ("RGBA", "VALUE")]
        # Factor(float), A(rgba), B(rgba)
        fs = m.inputs[0]
        A = [i for i in m.inputs if i.name == "A" and i.type == "RGBA"][0]
        B = [i for i in m.inputs if i.name == "B" and i.type == "RGBA"][0]
        for s, d in ((fac, fs), (a, A), (b, B)):
            if isinstance(s, (int, float)):
                d.default_value = s
            elif isinstance(s, tuple):
                d.default_value = (*s, 1) if len(s) == 3 else s
            else:
                self.l(s, d)
        return [o for o in m.outputs if o.type == "RGBA"][0]

    def fmix(self, fac, a, b):
        m = self.n("ShaderNodeMix", data_type="FLOAT")
        m.clamp_factor = True
        A = [i for i in m.inputs if i.name == "A" and i.type == "VALUE"][0]
        B = [i for i in m.inputs if i.name == "B" and i.type == "VALUE"][0]
        for s, d in ((fac, m.inputs[0]), (a, A), (b, B)):
            if isinstance(s, (int, float)):
                d.default_value = s
            else:
                self.l(s, d)
        return [o for o in m.outputs if o.type == "VALUE"][0]

    def noise(self, vec, scale, detail=6, rough=0.55, dist=0.0, out="Fac", w=None):
        nd = self.n("ShaderNodeTexNoise", noise_dimensions="4D" if w is not None else "3D")
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Detail"].default_value = detail
        nd.inputs["Roughness"].default_value = rough
        nd.inputs["Distortion"].default_value = dist
        if w is not None:
            nd.inputs["W"].default_value = w
        self.l(vec, nd.inputs["Vector"])
        return nd.outputs[out]

    def voronoi(self, vec, scale, out="Distance", feature="F1", rand=1.0):
        nd = self.n("ShaderNodeTexVoronoi", feature=feature)
        nd.inputs["Scale"].default_value = scale
        nd.inputs["Randomness"].default_value = rand
        self.l(vec, nd.inputs["Vector"])
        return nd.outputs[out]

    def mapping(self, vec, scale=(1, 1, 1), loc=(0, 0, 0)):
        m = self.n("ShaderNodeMapping")
        m.inputs["Scale"].default_value = scale
        m.inputs["Location"].default_value = loc
        self.l(vec, m.inputs["Vector"])
        return m.outputs[0]

    def ramp(self, fac, stops):
        r = self.n("ShaderNodeValToRGB")
        el = r.color_ramp.elements
        while len(el) < len(stops):
            el.new(0.5)
        for e, (p, c) in zip(el, stops):
            e.position = p
            e.color = (*c, 1)
        self.l(fac, r.inputs["Fac"])
        return r.outputs["Color"]


def _kind_stone(b, P, co, ao, edge):
    """돌: 큰 얼룩 + 돌마다 색 차이 + 결 + 구멍 + 금 + 모서리 닳음 + 틈새 때."""
    s = P.get("scale", 1.0)
    big = b.noise(co, 0.9 * s, 8, 0.62)
    mid = b.noise(co, 4.0 * s, 6, 0.55)
    fine = b.noise(co, 38 * s, 4, 0.6)
    blk = b.n("ShaderNodeAttribute", attribute_name="blk", attribute_type="GEOMETRY").outputs["Fac"]
    strata = b.n("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Z", wave_profile="SIN")
    strata.inputs["Scale"].default_value = 1.6 * s
    strata.inputs["Distortion"].default_value = 14.0
    strata.inputs["Detail"].default_value = 3.0
    b.l(co, strata.inputs["Vector"])
    strata = strata.outputs["Fac"]
    # 금(crack)
    cn = b.noise(co, 2.2 * s, 10, 0.6, dist=0.4)
    crack = b.mr(b.math("ABSOLUTE", b.math("SUBTRACT", cn, 0.5)), 0.0, 0.012 * P.get("crackw", 1.0), 1.0, 0.0)
    cmask = b.mr(b.noise(co, 0.7 * s, 2, 0.5, w=None), 0.48, 0.62, 0.0, 1.0)
    crack = b.math("MULTIPLY", crack, b.math("MULTIPLY", cmask, P.get("crack", 0.6)))
    # 구멍(pit)
    vd = b.voronoi(co, 16 * s)
    pit = b.mr(vd, 0.02, 0.11, 1.0, 0.0, "SMOOTHSTEP")
    pmask = b.mr(b.noise(co, 2.5 * s, 3), 0.5, 0.65, 0.0, 1.0)
    pit = b.math("MULTIPLY", pit, b.math("MULTIPLY", pmask, P.get("pits", 0.7)))
    # 색
    dark, light = P["dark"], P["light"]
    mid_c = tuple((a + c) / 2 for a, c in zip(dark, light))
    pock = b.noise(co, 11 * s, 8, 0.7)
    streak = b.mr(b.noise(b.mapping(co, (9.0, 9.0, 0.5)), 1.2 * s, 6, 0.6), 0.45, 0.7, 0.0, 1.0)
    tone = b.ramp(b.math("ADD", b.math("MULTIPLY", big, 0.88), b.math("MULTIPLY", strata, 0.12)),
                  [(0.32, dark), (0.5, mid_c), (0.68, light)])
    hsv = b.n("ShaderNodeHueSaturation")
    b.l(tone, hsv.inputs["Color"])
    b.l(b.math("ADD", b.math("MULTIPLY", blk, 0.05), 0.475), hsv.inputs["Hue"])
    b.l(b.math("ADD", b.math("MULTIPLY", blk, 0.5 * P.get("blkvar", 1.0)), 1 - 0.25 * P.get("blkvar", 1.0)), hsv.inputs["Value"])
    hsv.inputs["Saturation"].default_value = 1.0
    col = hsv.outputs["Color"]
    col = b.mix(b.math("MULTIPLY", b.mr(fine, 0.3, 0.7, 0, 1), 0.25), col, (0.0, 0.0, 0.0), "MIX")
    col = b.mix(b.math("MULTIPLY", b.mr(mid, 0.35, 0.65, 0, 1), 0.18), col, tuple(c * 1.15 for c in light))
    col = b.mix(b.math("MULTIPLY", b.mr(pock, 0.5, 0.75, 0, 1), 0.35), col, tuple(c * 0.55 for c in dark))
    col = b.mix(b.math("MULTIPLY", streak, P.get("streak", 0.35)), col, tuple(c * 0.5 for c in dark))
    # 이끼·물때 (선택)
    if P.get("moss", 0) > 0:
        mz = b.n("ShaderNodeSeparateXYZ")
        b.l(co, mz.inputs[0])
        low = b.mr(mz.outputs["Z"], P.get("moss_h", 1.2), 0.0, 0.0, 1.0)
        mm = b.mr(b.math("ADD", b.math("MULTIPLY", low, 0.6), b.math("MULTIPLY", b.noise(co, 3.0, 6, 0.6), 0.7)), 0.62, 0.82, 0, 1)
        col = b.mix(b.math("MULTIPLY", mm, P["moss"]), col, (0.10, 0.16, 0.05))
    # 모서리 닳음(밝게) / 금·구멍·틈새(어둡게)
    col = b.mix(b.math("MULTIPLY", edge, P.get("edgewear", 0.5)), col, tuple(min(1, c * 1.25) for c in light))
    col = b.mix(b.math("MULTIPLY", b.math("ADD", crack, pit, clamp=True), 0.8), col, tuple(c * 0.35 for c in dark))
    dirt = b.mr(ao, 0.0, 1.0, 1 - P.get("dirt", 0.6), 1.0)
    col = b.mix(b.math("SUBTRACT", 1.0, dirt), col, tuple(c * 0.25 for c in dark))
    # 높이
    h = b.math("ADD", b.math("MULTIPLY", big, 0.35), b.math("MULTIPLY", mid, 0.25))
    h = b.math("ADD", h, b.math("MULTIPLY", fine, 0.14))
    h = b.math("ADD", h, b.math("MULTIPLY", pock, 0.3))
    h = b.math("SUBTRACT", h, b.math("MULTIPLY", crack, 0.9))
    h = b.math("SUBTRACT", h, b.math("MULTIPLY", pit, 0.6))
    r0, r1 = P.get("rough", (0.72, 0.95))
    rough = b.mr(fine, 0.3, 0.7, r0, r1)
    rough = b.math("ADD", rough, b.math("MULTIPLY", crack, 0.1), clamp=True)
    return dict(col=col, rough=rough, metal=0.0, h=h, hs=P.get("bump", 1.6))


def _kind_iron(b, P, co, ao, edge):
    n1 = b.noise(co, 9, 8, 0.65)
    n2 = b.noise(co, 60, 3, 0.5)
    rust = b.mr(b.math("ADD", n1, b.math("MULTIPLY", b.math("SUBTRACT", 1.0, ao), 0.6)), 0.45, 0.62, 0.0, 1.0)
    rust = b.math("MULTIPLY", rust, P.get("rust", 0.8))
    iron = b.mix(b.mr(n2, 0.3, 0.7, 0, 1), (0.06, 0.06, 0.065), (0.13, 0.12, 0.12))
    iron = b.mix(b.math("MULTIPLY", edge, 0.8), iron, (0.45, 0.43, 0.4))
    rc = b.ramp(n2, [(0.3, (0.18, 0.06, 0.02)), (0.7, (0.42, 0.18, 0.06))])
    col = b.mix(rust, iron, rc)
    col = b.mix(b.math("SUBTRACT", 1.0, ao), col, (0.02, 0.015, 0.01))
    metal = b.math("SUBTRACT", 1.0, rust)
    rough = b.fmix(rust, b.mr(n2, 0.3, 0.7, 0.32, 0.5), 0.9)
    h = b.math("ADD", b.math("MULTIPLY", rust, b.math("MULTIPLY", n2, 0.5)), b.math("MULTIPLY", n1, 0.15))
    return dict(col=col, rough=rough, metal=metal, h=h, hs=P.get("bump", 0.6))


def _kind_bark(b, P, co, ao, edge):
    st = b.mapping(co, (0.25, 7.0, 7.0))           # X(길이) 방향으로 늘어난 골
    ridge = b.noise(st, 3.0, 8, 0.6, dist=0.6)
    ridge = b.math("ABSOLUTE", b.math("SUBTRACT", ridge, 0.5))
    ridge = b.mr(ridge, 0.0, 0.18, 0.0, 1.0)
    fine = b.noise(co, 30, 5, 0.6)
    knot = b.mr(b.voronoi(b.mapping(co, (0.6, 1.4, 1.4)), 1.3), 0.0, 0.12, 1.0, 0.0, "SMOOTHSTEP")
    col = b.ramp(b.math("ADD", b.math("MULTIPLY", ridge, 0.7), b.math("MULTIPLY", fine, 0.3)),
                 [(0.15, (0.035, 0.022, 0.014)), (0.55, (0.16, 0.105, 0.065)), (0.9, (0.33, 0.25, 0.17))])
    col = b.mix(b.math("MULTIPLY", knot, 0.7), col, (0.05, 0.03, 0.02))
    col = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, ao), 0.8), col, (0.01, 0.008, 0.005))
    h = b.math("ADD", b.math("MULTIPLY", ridge, 0.8), b.math("MULTIPLY", fine, 0.2))
    h = b.math("SUBTRACT", h, b.math("MULTIPLY", knot, 0.4))
    return dict(col=col, rough=b.mr(fine, 0.3, 0.7, 0.8, 0.97), metal=0.0, h=h, hs=P.get("bump", 2.0))


def _kind_endgrain(b, P, co, ao, edge):
    yz = b.mapping(co, (0.0, 1.0, 1.0))
    w = b.n("ShaderNodeTexWave", wave_type="RINGS", rings_direction="SPHERICAL", wave_profile="SAW")
    w.inputs["Scale"].default_value = 9.0
    w.inputs["Distortion"].default_value = 2.0
    w.inputs["Detail"].default_value = 3.0
    b.l(yz, w.inputs["Vector"])
    rings = w.outputs["Fac"]
    fine = b.noise(co, 40, 4)
    col = b.ramp(b.math("ADD", b.math("MULTIPLY", rings, 0.6), b.math("MULTIPLY", fine, 0.4)),
                 [(0.2, (0.22, 0.13, 0.06)), (0.6, (0.42, 0.28, 0.14)), (0.95, (0.55, 0.4, 0.22))])
    crack = b.mr(b.voronoi(b.mapping(co, (0, 1, 1)), 2.2, "Distance", "DISTANCE_TO_EDGE"), 0.0, 0.015, 1.0, 0.0)
    col = b.mix(crack, col, (0.04, 0.025, 0.012))
    col = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, ao), 0.7), col, (0.02, 0.01, 0.005))
    h = b.math("SUBTRACT", b.math("MULTIPLY", rings, 0.3), b.math("MULTIPLY", crack, 1.0))
    return dict(col=col, rough=b.mr(fine, 0.3, 0.7, 0.7, 0.9), metal=0.0, h=h, hs=0.8)


def _kind_rope(b, P, co, ao, edge):
    w = b.n("ShaderNodeTexWave", wave_type="BANDS", bands_direction="DIAGONAL", wave_profile="SIN")
    w.inputs["Scale"].default_value = 55.0
    w.inputs["Distortion"].default_value = 1.0
    b.l(co, w.inputs["Vector"])
    f = b.noise(co, 80, 4)
    col = b.ramp(b.math("ADD", b.math("MULTIPLY", w.outputs["Fac"], 0.6), b.math("MULTIPLY", f, 0.4)),
                 [(0.2, (0.2, 0.14, 0.07)), (0.8, (0.5, 0.4, 0.24))])
    col = b.mix(b.math("MULTIPLY", b.math("SUBTRACT", 1.0, ao), 0.8), col, (0.03, 0.02, 0.01))
    return dict(col=col, rough=0.95, metal=0.0, h=b.math("ADD", w.outputs["Fac"], b.math("MULTIPLY", f, 0.3)), hs=1.0)


def _kind_gold(b, P, co, ao, edge):
    ham = b.voronoi(co, P.get("ham", 45), "Distance")
    n1 = b.noise(co, 6, 6, 0.6)
    col = b.ramp(n1, [(0.3, (0.80, 0.52, 0.16)), (0.7, (1.0, 0.76, 0.33))])
    tarn = b.mr(b.math("SUBTRACT", 1.0, ao), 0.15, 0.6, 0.0, 1.0)
    col = b.mix(b.math("MULTIPLY", tarn, P.get("tarnish", 0.8)), col, (0.18, 0.09, 0.02))
    col = b.mix(b.math("MULTIPLY", edge, 0.5), col, (1.0, 0.88, 0.55))
    rough = b.math("ADD", b.mr(n1, 0.3, 0.7, 0.16, 0.32), b.math("MULTIPLY", tarn, 0.35), clamp=True)
    h = b.math("ADD", b.math("MULTIPLY", ham, 0.6), b.math("MULTIPLY", n1, 0.2))
    return dict(col=col, rough=rough, metal=b.mr(tarn, 0.0, 1.0, 1.0, 0.75), h=h, hs=P.get("bump", 0.35))


def _kind_flat(b, P, co, ao, edge):
    """한 색(어두운 구멍 바닥 등)"""
    c = P.get("color", (0.02, 0.02, 0.02))
    col = b.mix(b.math("SUBTRACT", 1.0, ao), c, tuple(x * 0.3 for x in c))
    return dict(col=col, rough=P.get("r", 0.9), metal=P.get("m", 0.0), h=b.noise(co, 20, 3), hs=0.3)


KINDS = dict(stone=_kind_stone, iron=_kind_iron, bark=_kind_bark, endgrain=_kind_endgrain,
             rope=_kind_rope, gold=_kind_gold, flat=_kind_flat)


def proc_mat(name, parts, bevel_r=0.012, depth_fade=None):
    """parts: [(kind, params)] — 면 속성 mat=i 인 곳에 i번째 재질."""
    m = bpy.data.materials.new(name)
    b = NB(m)
    bsdf = [n for n in b.N if n.type == "BSDF_PRINCIPLED"][0]
    co = b.n("ShaderNodeTexCoord").outputs["Object"]
    aon = b.n("ShaderNodeAmbientOcclusion", samples=16, only_local=False)
    aon.inputs["Distance"].default_value = 0.22
    ao = aon.outputs["AO"]
    bev = b.n("ShaderNodeBevel", samples=8)
    bev.inputs["Radius"].default_value = bevel_r
    geo = b.n("ShaderNodeNewGeometry")
    vm = b.n("ShaderNodeVectorMath", operation="DOT_PRODUCT")
    b.l(bev.outputs[0], vm.inputs[0])
    b.l(geo.outputs["Normal"], vm.inputs[1])
    edge = b.mr(vm.outputs["Value"], 0.995, 0.93, 0.0, 1.0)
    outs = [KINDS[k](b, P, co, ao, edge) for k, P in parts]
    if len(outs) == 1:
        R = outs[0]
        col, rough, metal = R["col"], R["rough"], R["metal"]
        h = b.math("MULTIPLY", R["h"], R["hs"])
    else:
        mat_a = b.n("ShaderNodeAttribute", attribute_name="mat", attribute_type="GEOMETRY").outputs["Fac"]
        col, rough, metal, h = None, None, None, None
        for i, R in enumerate(outs):
            if i == 0:
                col, rough, metal, h = R["col"], R["rough"], R["metal"], b.math("MULTIPLY", R["h"], R["hs"])
                continue
            msk = b.math("COMPARE", mat_a, float(i))
            b.nt.nodes[-1].inputs[2].default_value = 0.5
            col = b.mix(msk, col, R["col"])
            rough = b.fmix(msk, rough, R["rough"])
            metal = b.fmix(msk, metal, R["metal"])
            h = b.fmix(msk, h, b.math("MULTIPLY", R["h"], R["hs"]))
    if depth_fade:
        z0, z1 = depth_fade
        sz = b.n("ShaderNodeSeparateXYZ")
        b.l(co, sz.inputs[0])
        col = b.mix(b.mr(sz.outputs["Z"], z1, z0, 0.0, 0.92), col, (0.0, 0.0, 0.0))
    for s, d in ((col, "Base Color"), (rough, "Roughness"), (metal, "Metallic")):
        if isinstance(s, (int, float)):
            bsdf.inputs[d].default_value = s
        else:
            b.l(s, bsdf.inputs[d])
    bump = b.n("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.8
    bump.inputs["Distance"].default_value = 0.02
    b.l(h, bump.inputs["Height"])
    b.l(bev.outputs[0], bump.inputs["Normal"])
    b.l(bump.outputs[0], bsdf.inputs["Normal"])
    return m


# ---------------------------------------------------------------- UV · 굽기 · 내보내기
def select_only(objs, active=None):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]


def unwrap(ob, margin=0.004, angle=78):
    select_only([ob])
    with bpy.context.temp_override(active_object=ob, object=ob, selected_objects=[ob], selected_editable_objects=[ob]):
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin, area_weight=0.0,
                                 correct_aspect=True, scale_to_bounds=False)
        bpy.ops.uv.pack_islands(margin=margin, rotate=True, shape_method="CONCAVE")
        bpy.ops.object.mode_set(mode="OBJECT")


def bake(ob, res=2048, samples=32, maps=("basecolor", "roughness", "metallic", "normal", "ao")):
    import bake_maps
    nm = ob.name
    r = bake_maps.run(low=nm, maps=list(maps), res=res, samples=samples, margin_px=8, out=TEX,
                      name=nm, pack_orm=True, device="GPU")
    return r


def gltf_output_group():
    ng = bpy.data.node_groups.get("glTF Material Output")
    if ng:
        return ng
    ng = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    ng.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    ng.nodes.new("NodeGroupInput")
    return ng


def final_mat(ob, mname, emissive=None):
    """구운 텍스처로 glTF용 재질을 만든다."""
    nm = ob.name
    m = bpy.data.materials.new(mname)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = [n for n in N if n.type == "BSDF_PRINCIPLED"][0]

    def img(suf, data):
        p = os.path.join(TEX, f"T_{nm}_{suf}.png")
        im = bpy.data.images.load(p, check_existing=True)
        im.colorspace_settings.name = "Non-Color" if data else "sRGB"
        n = N.new("ShaderNodeTexImage")
        n.image = im
        return n

    bc = img("BC", False)
    L.new(bc.outputs["Color"], bsdf.inputs["Base Color"])
    orm = img("ORM", True)
    sep = N.new("ShaderNodeSeparateColor")
    L.new(orm.outputs["Color"], sep.inputs[0])
    L.new(sep.outputs[1], bsdf.inputs["Roughness"])
    L.new(sep.outputs[2], bsdf.inputs["Metallic"])
    g = N.new("ShaderNodeGroup")
    g.node_tree = gltf_output_group()
    L.new(sep.outputs[0], g.inputs["Occlusion"])
    nn = img("N", True)
    nmap = N.new("ShaderNodeNormalMap")
    L.new(nn.outputs["Color"], nmap.inputs["Color"])
    L.new(nmap.outputs[0], bsdf.inputs["Normal"])
    if emissive:
        bsdf.inputs["Emission Color"].default_value = (*emissive[0], 1)
        bsdf.inputs["Emission Strength"].default_value = emissive[1]
    ob.data.materials.clear()
    ob.data.materials.append(m)
    return m


def plain_mat(name, color, metal=0.0, rough=0.5, emit=None):
    m = bpy.data.materials.new(name)
    bsdf = [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*emit[0], 1)
        bsdf.inputs["Emission Strength"].default_value = emit[1]
    return m


def strip_attrs(ob):
    for k in ("blk", "mat"):
        a = ob.data.attributes.get(k)
        if a:
            ob.data.attributes.remove(a)


def export(objs, fname):
    os.makedirs(OUT, exist_ok=True)
    for o in objs:
        if o.type == "MESH":
            strip_attrs(o)
    select_only(objs)
    path = os.path.join(OUT, fname)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
                              export_yup=True, export_image_format="WEBP", export_image_quality=88,
                              export_materials="EXPORT", export_animations=False, export_cameras=False,
                              export_lights=False, export_attributes=False, export_extras=False)
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs if o.type == "MESH")
    return dict(file=path, kb=round(os.path.getsize(path) / 1024), tris=tris)


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def finish(ob, mname, res, samples=32, emissive=None):
    unwrap(ob)
    r = bake(ob, res, samples)
    final_mat(ob, mname, emissive)
    return r
