"""유령 잡기(아파트 + 전래 귀신) 3D 키트 공용 도구. bb_common(야구 키트)·tk_common(신전 키트)을 이어 쓴다.

캐릭터는 매끈한 장난감 느낌: 같은 색 조각은 합쳐서(복셀) 한 덩어리로, 색마다 재질 하나.
블렌더 앞 = -Y (three.js 에서 +Z, 카메라 쪽). 위 = +Z.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Quaternion

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bb_common as bb  # noqa: E402
tk = bb.tk
OUT = os.path.join(tk.KIT, "public", "assets", "ghost")
bb.OUT = OUT
tk.OUT = OUT
TAU = math.pi * 2
V = Vector


def _merge(bm, t):
    me = bpy.data.meshes.new("t")
    t.to_mesh(me)
    t.free()
    bm.from_mesh(me)
    bpy.data.meshes.remove(me)


class Part:
    """재질별로 조각을 모은다. blob=True 인 재질은 복셀로 합쳐 매끈하게."""

    def __init__(self):
        self.bms = {}
        self.blob = {}
        self.mats = {}

    def mat(self, key, color, rough=0.45, metal=0.0, emit=None, blob=False):
        self.mats[key] = tk.plain_mat("M_" + key, color, metal, rough, emit)
        self.blob[key] = blob
        self.bms.setdefault(key, bmesh.new())
        return key

    def _bm(self, key):
        return self.bms[key]

    # -------- 기본 도형
    def ell(self, key, c, r, u=32, v=18, rot=None, fn=None):
        t = bmesh.new()
        bmesh.ops.create_uvsphere(t, u_segments=u, v_segments=v, radius=1.0)
        q = rot if rot is not None else Quaternion()
        for vv in t.verts:
            p = V((vv.co.x * r[0], vv.co.y * r[1], vv.co.z * r[2]))
            if fn:
                p = fn(p)
            vv.co = V(c) + q @ p
        _merge(self._bm(key), t)

    def cap(self, key, a, b, r0, r1, seg=20, ends=True):
        A, B = V(a), V(b)
        d = B - A
        t = bmesh.new()
        bmesh.ops.create_cone(t, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=d.length)
        q = V((0, 0, 1)).rotation_difference(d.normalized())
        for vv in t.verts:
            vv.co = (A + B) / 2 + q @ vv.co
        _merge(self._bm(key), t)
        if ends:
            if r0 > 0.002:
                self.ell(key, A, (r0, r0, r0), 16, 10)
            if r1 > 0.002:
                self.ell(key, B, (r1, r1, r1), 16, 10)

    def cone(self, key, a, b, r0, r1=0.0, seg=20):
        self.cap(key, a, b, r0, max(r1, 0.0005), seg, ends=False)

    def tube(self, key, pts, radii, seg=14, cap=True):
        """점들을 따라 굵기가 변하는 관 (꼬리·눈썹·입 선)."""
        t = bmesh.new()
        rings = []
        n = len(pts)
        prev_x = None
        for i, p in enumerate(pts):
            p = V(p)
            a = V(pts[max(0, i - 1)]); b2 = V(pts[min(n - 1, i + 1)])
            d = (b2 - a).normalized()
            if prev_x is None:
                up = V((0, 0, 1)) if abs(d.z) < 0.9 else V((1, 0, 0))
                x = d.cross(up).normalized()
            else:
                x = (prev_x - d * prev_x.dot(d)).normalized()
            prev_x = x
            y = d.cross(x)
            r = radii[i]
            rings.append([t.verts.new(p + (x * math.cos(TAU * k / seg) + y * math.sin(TAU * k / seg)) * r) for k in range(seg)])
        for i in range(n - 1):
            for k in range(seg):
                t.faces.new((rings[i][k], rings[i][(k + 1) % seg], rings[i + 1][(k + 1) % seg], rings[i + 1][k]))
        if cap:
            t.faces.new(list(reversed(rings[0])))
            t.faces.new(rings[-1])
        _merge(self._bm(key), t)

    def box(self, key, c, s, bevel=0.0):
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=1.0)
        for vv in t.verts:
            vv.co = V((c[0] + vv.co.x * s[0], c[1] + vv.co.y * s[1], c[2] + vv.co.z * s[2]))
        if bevel:
            bmesh.ops.bevel(t, geom=list(t.edges), offset=bevel, segments=2, affect="EDGES", profile=0.5)
        _merge(self._bm(key), t)

    def lathe(self, key, prof, seg=32, c=(0, 0, 0)):
        """prof = [(r, z)...] 아래→위, 세로축으로 돌린 면."""
        t = bmesh.new()
        rings = []
        for r, z in prof:
            if r < 1e-4:
                rings.append([t.verts.new((c[0], c[1], c[2] + z))])
            else:
                rings.append([t.verts.new((c[0] + r * math.cos(TAU * k / seg), c[1] + r * math.sin(TAU * k / seg), c[2] + z)) for k in range(seg)])
        for i in range(len(rings) - 1):
            A, B = rings[i], rings[i + 1]
            if len(A) == 1 and len(B) > 1:
                for k in range(seg):
                    t.faces.new((A[0], B[k], B[(k + 1) % seg]))
            elif len(B) == 1 and len(A) > 1:
                for k in range(seg):
                    t.faces.new((A[k], A[(k + 1) % seg], B[0]))
            else:
                for k in range(seg):
                    t.faces.new((A[k], A[(k + 1) % seg], B[(k + 1) % seg], B[k]))
        _merge(self._bm(key), t)

    def star(self, key, c, r_out, r_in, depth, n=5, rot=0.0):
        """앞(-Y)을 보는 통통한 별 (XZ 평면)."""
        t = bmesh.new()
        front, back = [], []
        for i in range(n * 2):
            a = rot + math.pi / 2 + math.pi * i / n
            r = r_out if i % 2 == 0 else r_in
            x, z = c[0] + math.cos(a) * r, c[2] + math.sin(a) * r
            front.append(t.verts.new((x, c[1] - depth / 2, z)))
            back.append(t.verts.new((x, c[1] + depth / 2, z)))
        cf = t.verts.new((c[0], c[1] - depth * 1.1, c[2]))
        cb = t.verts.new((c[0], c[1] + depth * 1.1, c[2]))
        m = len(front)
        for i in range(m):
            j = (i + 1) % m
            t.faces.new((front[i], front[j], back[j], back[i]))
            t.faces.new((cf, front[j], front[i]))
            t.faces.new((cb, back[i], back[j]))
        _merge(self._bm(key), t)

    # -------- 마무리
    def build(self, name, voxel=0.014, blob_tris=6000):
        objs = []
        for key, bm in self.bms.items():
            if not bm.verts:
                continue
            bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
            ob = bb.bm_to_obj(bm, f"{name}_{key}")
            ob.data.materials.append(self.mats[key])
            if self.blob[key]:
                md = ob.modifiers.new("rm", "REMESH"); md.mode = "VOXEL"; md.voxel_size = voxel
                bb.apply_mods(ob)
                n = tk.tris(ob)
                if n > blob_tris:
                    md = ob.modifiers.new("dc", "DECIMATE"); md.ratio = blob_tris / n
                    bb.apply_mods(ob)
                md = ob.modifiers.new("sm", "SMOOTH"); md.factor = 0.5; md.iterations = 2
                bb.apply_mods(ob)
            ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
            objs.append(ob)
        self.bms = {}
        ob = bb.join(objs, name)
        return ob


def normalize(ob, radius=1.0, pivot=None):
    """바운딩 박스 가운데를 원점으로, 가장 긴 반지름을 radius 로."""
    me = ob.data
    xs = [v.co for v in me.vertices]
    lo = V((min(p.x for p in xs), min(p.y for p in xs), min(p.z for p in xs)))
    hi = V((max(p.x for p in xs), max(p.y for p in xs), max(p.z for p in xs)))
    c = (lo + hi) / 2 if pivot is None else V(pivot)
    s = radius / (max(hi.x - lo.x, hi.z - lo.z) / 2)
    me.transform(Matrix.Scale(s, 4) @ Matrix.Translation(-c))
    me.update()
    return s


def eyes(P, key_w, key_b, cx, y, z, rx=0.08, rz=0.1, gap=0.12, look=(0, 0), shine="eyeshine"):
    """큰 만화 눈 (흰자 + 눈동자 + 반짝이)."""
    for s in (-1, 1):
        x = cx + s * gap
        if key_w:
            P.ell(key_w, (x, y, z), (rx, rx * 0.55, rz), 20, 12)
        P.ell(key_b, (x + look[0], y - rx * 0.45, z + look[1]), (rx * 0.62, rx * 0.35, rz * 0.66), 16, 10)
        if shine:
            P.ell(shine, (x + look[0] - rx * 0.2, y - rx * 0.72, z + look[1] + rz * 0.25), (rx * 0.18, rx * 0.1, rx * 0.18), 10, 6)
