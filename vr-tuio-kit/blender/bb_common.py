"""무지개 야구왕 3D 키트 공용 도구 (Blender 5.3, 백그라운드 실행용). tk_common(신전 키트)을 이어 쓴다.

좌표: 블렌더 X = 1루 쪽, Y = 외야(투수) 쪽, Z = 위. 홈플레이트가 원점.
glTF 로 내보내면 three.js 에서 (x, z, -y) 가 되어 게임 좌표(투수 = -Z)와 맞는다.
넓은 면(잔디·흙·콘크리트)은 '반복 텍스처'를 구워 월드 좌표 UV 로 깐다.
"""
import bpy, bmesh, math, os, sys, json
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tk_common as tk  # noqa: E402

OUT = os.path.join(tk.KIT, "public", "assets", "ballpark")
tk.OUT = OUT
TEX = tk.TEX
TAU = math.pi * 2


# ---------------------------------------------------------------- 반복(타일) 텍스처
def torus(b, uv, Ru, Rv):
    """UV(0~1) → 4D 토러스 좌표 (vec3, w). 노이즈가 가장자리에서 이어져 반복 텍스처가 된다."""
    sep = b.n("ShaderNodeSeparateXYZ")
    b.l(uv, sep.inputs[0])
    au = b.math("MULTIPLY", sep.outputs["X"], TAU)
    av = b.math("MULTIPLY", sep.outputs["Y"], TAU)
    x = b.math("MULTIPLY", b.math("COSINE", au), Ru)
    y = b.math("MULTIPLY", b.math("SINE", au), Ru)
    z = b.math("MULTIPLY", b.math("COSINE", av), Rv)
    w = b.math("MULTIPLY", b.math("SINE", av), Rv)
    c = b.n("ShaderNodeCombineXYZ")
    b.l(x, c.inputs[0]); b.l(y, c.inputs[1]); b.l(z, c.inputs[2])
    return c.outputs[0], w


def noise4(b, t, scale, detail=4, rough=0.55, dist=0.0, out="Fac"):
    vec, w = t
    nd = b.n("ShaderNodeTexNoise", noise_dimensions="4D")
    nd.inputs["Scale"].default_value = scale
    nd.inputs["Detail"].default_value = detail
    nd.inputs["Roughness"].default_value = rough
    nd.inputs["Distortion"].default_value = dist
    b.l(vec, nd.inputs["Vector"]); b.l(w, nd.inputs["W"])
    return nd.outputs[out]


def voro4(b, t, scale, out="Distance", feature="F1", rand=1.0):
    vec, w = t
    nd = b.n("ShaderNodeTexVoronoi", voronoi_dimensions="4D", feature=feature)
    nd.inputs["Scale"].default_value = scale
    nd.inputs["Randomness"].default_value = rand
    b.l(vec, nd.inputs["Vector"]); b.l(w, nd.inputs["W"])
    return nd


def bw(c):
    return tuple(c)


def bake_tile(name, size_m, build, res=2048, samples=8, bump_dist=0.004, bump_str=1.0):
    """size_m 짜리 정사각 반복 텍스처를 굽는다. build(b, uv, R) → dict(col, rough, h[, metal])."""
    tk.reset()
    bpy.ops.mesh.primitive_plane_add(size=size_m)
    ob = bpy.context.active_object
    ob.name = name
    m = bpy.data.materials.new("M_" + name)
    b = tk.NB(m)
    bsdf = [n for n in b.N if n.type == "BSDF_PRINCIPLED"][0]
    uv = b.n("ShaderNodeTexCoord").outputs["UV"]
    R = size_m / TAU
    o = build(b, uv, R)
    for key, sock in (("col", "Base Color"), ("rough", "Roughness"), ("metal", "Metallic")):
        s = o.get(key, 0.0)
        if isinstance(s, (int, float)):
            bsdf.inputs[sock].default_value = s
        elif isinstance(s, tuple):
            bsdf.inputs[sock].default_value = (*s, 1) if len(s) == 3 else s
        else:
            b.l(s, bsdf.inputs[sock])
    bump = b.n("ShaderNodeBump")
    bump.inputs["Strength"].default_value = bump_str
    bump.inputs["Distance"].default_value = bump_dist
    b.l(o["h"], bump.inputs["Height"])
    b.l(bump.outputs[0], bsdf.inputs["Normal"])
    ob.data.materials.append(m)
    import bake_maps
    return bake_maps.run(low=name, maps=["basecolor", "roughness", "metallic", "normal"], res=res,
                         samples=samples, margin_px=0, out=TEX, name=name, pack_orm=True, device="GPU")


def tex_mat(mname, tex, uvmap=None, emissive=None, color=None, alpha_tex=None, metal_rough=True):
    """구워 둔 T_<tex>_BC/ORM/N 로 glTF 재질."""
    m = bpy.data.materials.new(mname)
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    bsdf = [n for n in N if n.type == "BSDF_PRINCIPLED"][0]
    uvn = None
    if uvmap:
        uvn = N.new("ShaderNodeUVMap")
        uvn.uv_map = uvmap

    def img(suf, data):
        p = os.path.join(TEX, f"T_{tex}_{suf}.png")
        im = bpy.data.images.load(p, check_existing=True)
        im.colorspace_settings.name = "Non-Color" if data else "sRGB"
        n = N.new("ShaderNodeTexImage")
        n.image = im
        if uvn:
            L.new(uvn.outputs[0], n.inputs[0])
        return n

    bc = img("BC", False)
    L.new(bc.outputs["Color"], bsdf.inputs["Base Color"])
    if metal_rough:
        orm = img("ORM", True)
        sep = N.new("ShaderNodeSeparateColor")
        L.new(orm.outputs["Color"], sep.inputs[0])
        L.new(sep.outputs[1], bsdf.inputs["Roughness"])
        L.new(sep.outputs[2], bsdf.inputs["Metallic"])
    nn = img("N", True)
    nmap = N.new("ShaderNodeNormalMap")
    if uvmap:
        nmap.uv_map = uvmap
    L.new(nn.outputs["Color"], nmap.inputs["Color"])
    L.new(nmap.outputs[0], bsdf.inputs["Normal"])
    if emissive:
        bsdf.inputs["Emission Color"].default_value = (*emissive[0], 1)
        bsdf.inputs["Emission Strength"].default_value = emissive[1]
    return m


# ---------------------------------------------------------------- 메시 도우미
class Mesh:
    """꼭짓점 공유하며 다각형을 모으는 단순 메시 빌더 (UV 는 함수로)."""

    def __init__(self):
        self.v, self.f, self.key = [], [], {}

    def vid(self, p, weld=True):
        if weld:
            k = (round(p[0], 4), round(p[1], 4), round(p[2], 4))
            i = self.key.get(k)
            if i is not None:
                return i
            self.key[k] = len(self.v)
        self.v.append(tuple(p))
        return len(self.v) - 1

    def poly(self, pts, weld=True):
        ids = [self.vid(p, weld) for p in pts]
        out = []
        for i in ids:
            if not out or out[-1] != i:
                out.append(i)
        if len(out) > 2 and out[0] == out[-1]:
            out.pop()
        if len(set(out)) >= 3:
            self.f.append(out)

    def obj(self, name, uvf=None, mat=None, smooth=False, coll=None):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.validate()
        me.update()
        if uvf:
            uvl = me.uv_layers.new(name="UVMap")
            for poly in me.polygons:
                for li in poly.loop_indices:
                    co = me.vertices[me.loops[li].vertex_index].co
                    uvl.data[li].uv = uvf(co, poly.normal)
        if smooth:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        ob = bpy.data.objects.new(name, me)
        (coll or bpy.context.scene.collection).objects.link(ob)
        if mat:
            ob.data.materials.append(mat)
        return ob


def box_uv(scale, off=(0.0, 0.0, 0.0)):
    """면 방향에 따라 월드 좌표를 투영하는 UV (반복 텍스처용)."""
    def f(co, n):
        x, y, z = co.x + off[0], co.y + off[1], co.z + off[2]
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        if az >= ax and az >= ay:
            return (x / scale, y / scale)
        if ax >= ay:
            return ((y if n.x > 0 else -y) / scale, z / scale)
        return ((-x if n.y > 0 else x) / scale, z / scale)
    return f


def set_box_uv(ob, scale, name="UVMap"):
    me = ob.data
    uvl = me.uv_layers.get(name) or me.uv_layers.new(name=name)
    mw = ob.matrix_world
    f = box_uv(scale)
    for poly in me.polygons:
        n = (mw.to_3x3() @ poly.normal).normalized()
        for li in poly.loop_indices:
            co = mw @ me.vertices[me.loops[li].vertex_index].co
            uvl.data[li].uv = f(co, n)


def bm_to_obj(bm, name, mat=None, coll=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    if mat:
        me.materials.append(mat)
    return ob


def join(objs, name):
    objs = [o for o in objs if o]
    tk.select_only(objs, objs[0])
    with bpy.context.temp_override(active_object=objs[0], object=objs[0], selected_objects=objs,
                                   selected_editable_objects=objs):
        bpy.ops.object.join()
    objs[0].name = name
    objs[0].data.name = name
    return objs[0]


def apply_mods(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = bpy.data.meshes.new_from_object(ev)
    ob.modifiers.clear()
    old = ob.data
    ob.data = me
    bpy.data.meshes.remove(old)
    return ob


def apply_xform(ob):
    me = ob.data
    me.transform(ob.matrix_world)
    ob.matrix_world = Matrix.Identity(4)


def export_glb(objs, fname, extra=None):
    os.makedirs(OUT, exist_ok=True)
    tk.select_only(objs)
    path = os.path.join(OUT, fname)
    kw = dict(filepath=path, export_format="GLB", use_selection=True, export_apply=True,
              export_yup=True, export_image_format="WEBP", export_image_quality=88,
              export_materials="EXPORT", export_animations=False, export_cameras=False,
              export_lights=False, export_attributes=False, export_extras=False)
    if extra:
        kw.update(extra)
    bpy.ops.export_scene.gltf(**kw)
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs if o.type == "MESH")
    return dict(file=fname, kb=round(os.path.getsize(path) / 1024), tris=tris)


# ---------------------------------------------------------------- 2D 거리 함수(SDF)
def seg_dist(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def poly_sdf(p, pts):
    d = min(seg_dist(p, pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))
    x, y = p
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]; xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return -d if inside else d


def circle_sdf(p, c, r):
    return math.hypot(p[0] - c[0], p[1] - c[1]) - r


def clip(poly, f):
    """f(x,y) <= 0 인 부분만 남긴다 (모서리에서 선형 보간)."""
    if not poly:
        return poly
    out = []
    vals = [f(p) for p in poly]
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        fa, fb = vals[i], vals[(i + 1) % n]
        if fa <= 0:
            out.append(a)
        if (fa <= 0) != (fb <= 0):
            t = fa / (fa - fb)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


# ---------------------------------------------------------------- 경로(관중석 앞줄 등)
def fillet_path(pts, radius, step=0.6):
    """꺾인 선을 둥글게(필렛) → 촘촘한 점 목록."""
    P = [Vector((p[0], p[1])) for p in pts]
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a, b, c = P[i - 1], P[i], P[i + 1]
        d0 = (b - a).normalized(); d1 = (c - b).normalized()
        ang = math.acos(max(-1, min(1, d0.dot(d1))))
        if ang < 1e-3:
            out.append(b); continue
        t = radius * math.tan(ang / 2)
        p0 = b - d0 * t; p1 = b + d1 * t
        n0 = Vector((-d0.y, d0.x))
        if n0.dot(d1) < 0:
            n0 = -n0
        cen = p0 + n0 * radius
        a0 = math.atan2(p0.y - cen.y, p0.x - cen.x)
        a1 = math.atan2(p1.y - cen.y, p1.x - cen.x)
        da = (a1 - a0 + math.pi) % TAU - math.pi
        k = max(2, int(abs(da) * radius / step))
        for j in range(k + 1):
            aa = a0 + da * j / k
            out.append(cen + Vector((math.cos(aa), math.sin(aa))) * radius)
    out.append(P[-1])
    return out


def resample(pts, step):
    """같은 간격 점으로 다시 찍기. 반환 [(점, 방향)]"""
    L = [0.0]
    for i in range(1, len(pts)):
        L.append(L[-1] + (pts[i] - pts[i - 1]).length)
    total = L[-1]
    n = max(1, int(round(total / step)))
    res = []
    j = 0
    for k in range(n + 1):
        s = total * k / n
        while j < len(pts) - 2 and L[j + 1] < s:
            j += 1
        seg = pts[j + 1] - pts[j]
        t = 0 if seg.length == 0 else (s - L[j]) / seg.length
        res.append((pts[j] + seg * t, seg.normalized()))
    return res, total


def offset_path(pts, d):
    """경로를 왼쪽 법선 방향(진행 방향 기준 왼쪽)으로 d 만큼 평행 이동."""
    out = []
    n = len(pts)
    for i in range(n):
        a = pts[max(0, i - 1)]; b = pts[min(n - 1, i + 1)]
        t = (b - a).normalized()
        nl = Vector((-t.y, t.x))
        out.append(pts[i] + nl * d)
    return out
