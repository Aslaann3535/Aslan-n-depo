# Ward 13 - Gezgin (koridor yaratığı) modeli.
#
# Blender'da çalıştırma: Scripting sekmesi -> Aç (bu dosya) -> Run Script.
# Komut satırında: python hunter.py  (pip install bpy ile)
# Çıktı: Hunter.fbx (+ önizleme resimleri). Çıktı klasörü WARD13_OUT ortam değişkeniyle değiştirilebilir.
#   WARD13_RENDER=0 önizlemeyi atlar, WARD13_SHOTS=face,34 sadece seçilen çekimleri alır.
#
# Ölçü: 1 Blender birimi = 1 Roblox birimi (stud). Yaratık -Y yönüne bakar, Z yukarı.
# Oyun kodu modeli parçalara göre kullanır:
#   Parça adları "<Grup>_<Malzeme>": grup Pelvis/Torso/Head/LeftArm/RightArm/LeftLeg/RightLeg,
#   malzeme Skin/Gown/Bandage/Blood/Mouth/Teeth/Nails/Band/Dirt (renkleri oyun kodu verir).
#   İşaretler: Origin (yer), RootPoint (kalça yüksekliği), Front (ön), HeadCenter (kafanın ortası), J_<eklem> (eklem yerleri).
#   Oyun kodu işaretlerden boyutu ve yönü kendisi bulur; Studio'ya hangi ölçekte gelirse gelsin düzeltir.
import bpy
import bmesh
import math
import os
import random
from mathutils import Matrix, Vector, Euler, noise
from mathutils.bvhtree import BVHTree

random.seed(13)

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.path.expanduser("~")
OUT = os.environ.get("WARD13_OUT", os.path.join(HERE, "out"))
RENDER = os.environ.get("WARD13_RENDER", "1") == "1"
SHOTS = [s for s in os.environ.get("WARD13_SHOTS", "front,34,side,low,face").split(",") if s]
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# Renkler sadece önizleme için (oyunda kod verir)
COLORS = {
    "Skin": (0.085, 0.07, 0.056),
    "Gown": (0.1, 0.095, 0.08),
    "Bandage": (0.36, 0.31, 0.22),
    "Blood": (0.07, 0.008, 0.005),
    "Mouth": (0.008, 0.003, 0.003),
    "Teeth": (0.4, 0.34, 0.22),
    "Nails": (0.03, 0.025, 0.02),
    "Band": (0.75, 0.75, 0.72),
    "Dirt": (0.1, 0.075, 0.05),
}

# Eklemler (oyundaki blok modelle aynı yerler). Sol = yaratığın solu = +X.
HIP = 3.4
JOINTS = {
    "J_Waist": (0, 0, 3.5),
    "J_Neck": (0, 0, 6.0),
    "J_LeftShoulder": (0.95, 0, 5.95),
    "J_RightShoulder": (-0.95, 0, 5.95),
    "J_LeftHip": (0.42, 0, 3.35),
    "J_RightHip": (-0.42, 0, 3.35),
}

parts = {}


###########################################################################
# Yardımcılar
###########################################################################
def acc(name):
    if name not in parts:
        parts[name] = bmesh.new()
    return parts[name]


def add_bm(name, bm):
    me = bpy.data.meshes.new("tmp")
    bm.to_mesh(me)
    bm.free()
    acc(name).from_mesh(me)
    bpy.data.meshes.remove(me)


def add_mesh(name, me, remove=True):
    acc(name).from_mesh(me)
    if remove:
        bpy.data.meshes.remove(me)


def evaluate(me, mods, prep=None):
    """mods: [(tür, {özellik: değer})]. Değiştiricileri uygulanmış yeni mesh döndürür."""
    ob = bpy.data.objects.new("tmp", me)
    scene.collection.objects.link(ob)
    if prep:
        prep(ob)
    for kind, props in mods:
        m = ob.modifiers.new(kind, kind)
        for k, v in props.items():
            setattr(m, k, v)
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    return out


def decimate(me, tris):
    """Mesh'i yaklaşık 'tris' üçgene indirir (şekli korur)."""
    n = sum(len(p.vertices) - 2 for p in me.polygons)
    if n <= tris:
        return me
    out = evaluate(me, [("DECIMATE", {"ratio": tris / n})])
    bpy.data.meshes.remove(me)
    return out


def matrix(center, scale=(1, 1, 1), rot=(0, 0, 0)):
    return Matrix.Translation(Vector(center)) @ Euler(rot).to_matrix().to_4x4() @ Matrix.Diagonal((*scale, 1))


def sphere(name, center, radii, rot=(0, 0, 0), segs=(20, 14)):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs[0], v_segments=segs[1], radius=1.0)
    bmesh.ops.transform(bm, matrix=matrix(center, radii, rot), verts=bm.verts)
    add_bm(name, bm)


def cone(name, base, tip, r1, r2=0.0, segs=8):
    base, tip = Vector(base), Vector(tip)
    axis = tip - base
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=axis.length)
    rot = Vector((0, 0, 1)).rotation_difference(axis.normalized()).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation((base + tip) / 2) @ rot, verts=bm.verts)
    add_bm(name, bm)


def sculpt(me, fn, indexed=False):
    """Her noktayı kendi normali yönünde fn(konum) kadar iter (kabartma / çukur)."""
    n = len(me.vertices)
    co = [0.0] * (3 * n)
    nor = [0.0] * (3 * n)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", nor)
    for i in range(n):
        p = Vector(co[3 * i:3 * i + 3])
        d = fn(p, i) if indexed else fn(p)
        if d:
            co[3 * i] += nor[3 * i] * d
            co[3 * i + 1] += nor[3 * i + 1] * d
            co[3 * i + 2] += nor[3 * i + 2] * d
    me.vertices.foreach_set("co", co)
    me.update()


def skin_mesh(verts, edges, radii, levels=1):
    """Skin değiştiricisiyle organik uzuv: noktalar + bağlantılar + her noktanın (x, y) yarıçapı."""
    me = bpy.data.meshes.new("skin")
    me.from_pydata(verts, edges, [])
    ob = bpy.data.objects.new("skin", me)
    scene.collection.objects.link(ob)
    ob.modifiers.new("Skin", "SKIN")
    data = me.skin_vertices[0].data
    for i, r in enumerate(radii):
        data[i].radius = r if isinstance(r, tuple) else (r, r)
    data[0].use_root = True
    ob.modifiers.new("Sub", "SUBSURF").levels = levels
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    return out


def chain(points):
    return [(i, i + 1) for i in range(len(points) - 1)]


def tube(name, points, radius, segs=8, flat=1.0):
    """Bir çizgi boyunca boru (parmak, sargı ucu, kesici). flat<1 yassı şerit yapar."""
    pts = [Vector(p) for p in points]
    radii = radius if isinstance(radius, list) else [radius] * len(pts)
    bm = bmesh.new()
    rings = []
    prev_n = None
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        if prev_n is None:
            up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            n = t.cross(up).normalized()
        else:
            n = (prev_n - t * prev_n.dot(t)).normalized()
        prev_n = n
        b = t.cross(n)
        ring = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            ring.append(bm.verts.new(p + (n * math.cos(a) * flat + b * math.sin(a)) * radii[i]))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for k in range(segs):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % segs], rings[i + 1][(k + 1) % segs], rings[i + 1][k]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    add_bm(name, bm)


def relax_boundary(bm, iters=5):
    """Yırtık kenarlarındaki merdiven görüntüsünü yumuşatır (kenar noktalarını komşularının ortasına çeker)."""
    edge_verts = [v for v in bm.verts if any(e.is_boundary for e in v.link_edges)]
    for _ in range(iters):
        moves = []
        for v in edge_verts:
            nb = [e.other_vert(v) for e in v.link_edges if e.is_boundary]
            if len(nb) == 2:
                moves.append((v, (nb[0].co + nb[1].co) * 0.5))
        for v, target in moves:
            v.co = v.co * 0.4 + target * 0.6


def cloth(name, profile, segs=36, jag=0.25, holes=(), thickness=0.035, center=(0, 0), folds=0.0):
    """Asılı yırtık kumaş: profile = [(z, rx, ry), ...] yukarıdan aşağı. Alt kenarı tırtıklı, delikleri olan."""
    bm = bmesh.new()
    grid = []
    jags = [random.uniform(0, jag) for _ in range(segs)]
    n = len(profile)
    for j, (z, rx, ry) in enumerate(profile):
        f = j / (n - 1)
        row = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            wob = 1 + random.uniform(-0.02, 0.02) + folds * f * (0.6 * math.sin(a * 7 + 1.3) + 0.4 * math.sin(a * 13 + f * 4))
            zz = z + (jags[k] if j == n - 1 else 0) + (random.uniform(-0.012, 0.012) if 0 < j < n - 1 else 0)
            row.append(bm.verts.new((center[0] + math.cos(a) * rx * wob, center[1] + math.sin(a) * ry * wob, zz)))
        grid.append(row)
    for j in range(n - 1):
        for k in range(segs):
            a = 2 * math.pi * (k + 0.5) / segs
            z = (profile[j][0] + profile[j + 1][0]) / 2
            skip = False
            for (ha, hz, hw, hh) in holes:
                da = math.atan2(math.sin(a - ha), math.cos(a - ha))
                if (da / hw) ** 2 + ((z - hz) / hh) ** 2 < 1 + 0.6 * noise.noise(Vector((a * 2, z * 4, 0.5))):
                    skip = True
            if not skip:
                bm.faces.new((grid[j][k], grid[j][(k + 1) % segs], grid[j + 1][(k + 1) % segs], grid[j + 1][k]))
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    relax_boundary(bm)
    me = bpy.data.meshes.new("cloth")
    bm.to_mesh(me)
    bm.free()
    out = evaluate(me, [("SOLIDIFY", {"thickness": thickness, "offset": 1.0})])
    bpy.data.meshes.remove(me)
    add_mesh(name, out)


def lerp_profile(points, steps):
    """[(z, rx, ry)] noktaları arasını yumuşakça doldurur."""
    out = []
    for i in range(len(points) - 1):
        a, b = points[i], points[i + 1]
        for k in range(steps):
            t = k / steps
            t = t * t * (3 - 2 * t)
            out.append(tuple(a[c] + (b[c] - a[c]) * t for c in range(3)))
    out.append(points[-1])
    return out


def shell(src, offset, thickness, planes=(), keep=None, tear=None, push=None, subdiv=0):
    """Bir yüzeye oturan kabuk (önlük, sargı, leke).
    planes: [(nokta, normal)]: düzlemin normal tarafında kalan silinir (temiz kenar).
    keep(yüz merkezi) -> tutulacak yüzler, tear(yüz merkezi) -> yırtık delikler,
    push(nokta) -> ek kabarma (bol kumaş, kıvrım)."""
    bm = bmesh.new()
    bm.from_mesh(src)
    for co, no in planes:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=Vector(no).normalized(), clear_outer=True)
    if subdiv:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=subdiv, use_grid_fill=True)
    dead = []
    for f in bm.faces:
        c = f.calc_center_median()
        if (keep and not keep(c)) or (tear and tear(c)):
            dead.append(f)
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    if tear or keep:
        relax_boundary(bm)
    bm.normal_update()
    moves = [(v, v.normal.copy() * (offset + (push(v.co) if push else 0.0))) for v in bm.verts]
    for v, d in moves:
        v.co += d
    me = bpy.data.meshes.new("shell")
    bm.to_mesh(me)
    bm.free()
    out = evaluate(me, [("SOLIDIFY", {"thickness": thickness, "offset": 1.0})])
    bpy.data.meshes.remove(me)
    return out


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def bump(x, w):
    return math.exp(-(x / w) ** 2)


###########################################################################
# Beden: tek parça kurumuş deri (Skin değiştiricisi ile iskeletten), sonra eklem gruplarına bölünür.
# Referans: aşırı sıska, kaburgaları sayılan, beli incecik, kolları yere kadar uzun, parmakları pençe gibi.
###########################################################################
import numpy as np

NODES = []  # (nokta, (rx, ry))
SEGS = []  # (a, b, grup)


def node(p, r):
    NODES.append((Vector(p), r if isinstance(r, tuple) else (r, r)))
    return len(NODES) - 1


def limb(start, pts, group):
    prev, ids = start, []
    for p, r in pts:
        i = node(p, r)
        SEGS.append((prev, i, group))
        prev = i
        ids.append(i)
    return ids


claws = []  # (grup, uç, yön, uzunluk, kalınlık)

pelvis = node((0, 0.03, 3.4), (0.26, 0.18))  # kök
spine = limb(pelvis, [
    ((0, 0.07, 3.85), (0.14, 0.11)),  # incecik bel
    ((0, 0.05, 4.4), (0.29, 0.21)),  # alt kaburgalar
    ((0, 0.01, 4.95), (0.35, 0.24)),  # göğüs
    ((0, 0.03, 5.5), (0.37, 0.22)),
    ((0, 0.08, 5.95), (0.12, 0.11)),  # boyun dibi
], "Torso")
limb(spine[4], [((0, 0.03, 6.25), 0.085), ((0, -0.13, 6.52), 0.08), ((0, -0.28, 6.72), 0.085)], "Head")  # öne uzanan boyun

for side, arm_g, leg_g in ((1, "LeftArm", "LeftLeg"), (-1, "RightArm", "RightLeg")):
    sh = limb(spine[3], [((0.85 * side, 0.06, 5.86), 0.095)], "Torso")[0]
    arm = limb(sh, [
        ((0.99 * side, 0.08, 5.45), 0.078),  # omuz kası
        ((1.02 * side, 0.1, 4.8), 0.062),
        ((1.04 * side, 0.15, 4.2), (0.085, 0.092)),  # kemikli dirsek
        ((1.06 * side, 0.08, 3.75), 0.07),
        ((1.08 * side, -0.02, 3.1), 0.056),
        ((1.1 * side, -0.12, 2.5), (0.05, 0.04)),  # bilek
        ((1.1 * side, -0.17, 2.27), (0.082, 0.036)),
        ((1.1 * side, -0.2, 2.04), (0.078, 0.032)),  # avuç ucu
    ], arm_g)
    # Dört uzun, boğumlu, kıvrık parmak + başparmak
    for f, ln in enumerate((0.78, 0.9, 0.86, 0.72)):
        off = (f - 1.5) * 0.052
        x0, y0 = 1.1 * side, -0.2 + off
        curl = lambda t: Vector((-0.04 * side * t, -0.22 * t * t, 0))
        seg = []
        for t, r in ((0.0, 0.03), (0.33, 0.034), (0.6, 0.025), (0.78, 0.027), (1.0, 0.014)):
            seg.append((Vector((x0 + off * side * 0.3 * t, y0, 2.0 - 0.82 * ln * t)) + curl(t), r))
        ids = limb(arm[-1], seg, arm_g)
        tip, prev = NODES[ids[-1]][0], NODES[ids[-2]][0]
        claws.append((arm_g, tip, (tip - prev).normalized(), 0.11, 0.017))
    th = [(Vector((1.05 * side, -0.25, 2.2)), 0.033), (Vector((1.03 * side, -0.35, 1.99)), 0.027), (Vector((1.02 * side, -0.42, 1.82)), 0.014)]
    ids = limb(arm[-2], th, arm_g)
    claws.append((arm_g, th[-1][0], (th[-1][0] - th[-2][0]).normalized(), 0.08, 0.015))

    leg = limb(pelvis, [
        ((0.42 * side, 0.0, 3.3), 0.15),
        ((0.43 * side, -0.03, 2.9), 0.12),
        ((0.44 * side, -0.07, 2.4), 0.088),
        ((0.45 * side, -0.13, 2.0), 0.072),
        ((0.45 * side, -0.17, 1.84), (0.098, 0.092)),  # iri diz
        ((0.45 * side, -0.11, 1.64), 0.068),
        ((0.455 * side, 0.0, 1.38), (0.072, 0.082)),  # baldır
        ((0.46 * side, 0.03, 0.85), 0.052),
        ((0.46 * side, 0.06, 0.3), 0.046),  # bilek
    ], leg_g)
    limb(leg[-1], [((0.46 * side, 0.13, 0.09), (0.062, 0.058))], leg_g)  # topuk
    foot = limb(leg[-1], [((0.46 * side, -0.2, 0.07), (0.09, 0.038)), ((0.46 * side, -0.44, 0.06), (0.095, 0.032))], leg_g)
    for t in range(5):
        tx = 0.46 * side + (t - 2) * 0.042 * side
        ln = 0.2 - abs(t - 1.2) * 0.035
        toe = [(Vector((tx, -0.52, 0.05)), 0.021), (Vector((tx + (t - 2) * 0.012 * side, -0.48 - ln, 0.035)), 0.015)]
        limb(foot[-1], toe, leg_g)
        claws.append((leg_g, toe[1][0], Vector((0, -1, -0.3)).normalized(), 0.04, 0.013))


def g3(p, c, r):
    return math.exp(-((p - Vector(c)).length_squared / (r * r)))


def body_relief(p):
    """Deriye işlenmiş kemikler ve kurumuş, lif lif kaslar."""
    x, y, z = p
    d = 0.0
    if abs(x) < 0.6 and 3.55 < z < 6.0:
        a = abs(math.degrees(math.atan2(x, -y)))  # 0 = ön
        if a < 120 and 4.15 < z < 5.8:
            fade = 1 - smoothstep(90, 120, a)
            for i in range(8):
                gap = max(0, 5 - i) * 8  # alt kaburgalar ortada buluşmaz
                if a < gap:
                    continue
                zi = 4.28 + i * 0.185 + 0.15 * (a / 90) ** 1.5
                d += 0.04 * bump(z - zi, 0.045) * fade * smoothstep(gap, gap + 12, a)
            d -= 0.015 * fade
        if a < 18 and 4.9 < z < 5.8:
            d += 0.02 * bump(a, 6)  # göğüs kemiği
        if a < 95:
            d -= 0.04 * smoothstep(3.7, 3.95, z) * (1 - smoothstep(4.15, 4.4, z))  # çökük karın
        if y < 0 and 5.68 < z < 6.0 and 0.05 < abs(x) < 0.8:
            d += 0.045 * bump(z - (5.8 + 0.09 * abs(x)), 0.03)  # köprücük
        if a > 150:
            d += 0.018 * max(0.0, math.cos((z - 3.6) / 0.2 * 2 * math.pi)) * bump(x, 0.04)  # omurga
        if y > 0:
            for s in (1, -1):
                r = ((x - 0.28 * s) / 0.19) ** 2 + ((z - 5.35) / 0.27) ** 2
                if r < 1:
                    d += 0.04 * (1 - r) ** 0.5  # kürek kemikleri
        for s in (1, -1):
            d += 0.05 * g3(p, (0.22 * s, -0.08, 3.62), 0.07)  # kalça kemiği çıkıntısı
    return d + dry_skin(p)


def dry_skin(p):
    """Kurumuş deri: boylamasına kas lifleri, kırışıklar, kabarık damarlar, yer yer kabarcıklar."""
    x, y, z = p
    d = 0.018 * noise.noise(Vector((x * 22, y * 22, z * 2.2)))  # lifler
    d += 0.012 * noise.noise(p * 9) + 0.007 * noise.noise(p * 21 + Vector((3, 1, 7)))  # kırışık
    vein = 1 - abs(noise.noise(p * 5 + Vector((11, 5, 2))))
    d += 0.016 * smoothstep(0.82, 0.97, vein)  # damarlar (ince kabarık çizgiler)
    d += 0.03 * max(0.0, noise.noise(p * 11 + Vector((2, 9, 4))) - 0.55)  # yer yer kabarıklık
    return d


verts = [n[0] for n in NODES]
body = skin_mesh(verts, [(a, b) for a, b, _ in SEGS], [n[1] for n in NODES], levels=3)
# ince yerlerde (parmak, ayak) pürüz yarıçapla orantılı azalır ki parmaklar bozulmasın
vco = np.zeros(len(body.vertices) * 3)
body.vertices.foreach_get("co", vco)
vco = vco.reshape(-1, 3)
best_d = np.full(len(vco), np.inf)
local_r = np.full(len(vco), 0.12)
for a_, b_, _ in SEGS:
    A, Bp = np.array(NODES[a_][0]), np.array(NODES[b_][0])
    ra, rb = min(NODES[a_][1]), min(NODES[b_][1])
    ab = Bp - A
    t = np.clip(((vco - A) @ ab) / max(ab @ ab, 1e-9), 0, 1)
    dist = np.linalg.norm(vco - (A + t[:, None] * ab), axis=1)
    closer = dist < best_d
    best_d = np.where(closer, dist, best_d)
    local_r = np.where(closer, ra + (rb - ra) * t, local_r)
skin_scale = np.clip(local_r / 0.11, 0.2, 1.0)
sculpt(body, lambda p, i: body_relief(p) - dry_skin(p) * (1 - skin_scale[i]), indexed=True)
body = decimate(body, 32000)

# Grupları ayır: her yüz, en yakın kemik parçasının grubuna (yarıçapa göre ölçülü uzaklık)
cen = np.zeros(len(body.polygons) * 3)
body.polygons.foreach_get("center", cen)
cen = cen.reshape(-1, 3)
GROUP_NAMES = sorted({g for _, _, g in SEGS})
score = np.full((len(GROUP_NAMES), len(cen)), np.inf)
for a, b, g in SEGS:
    A, Bp = np.array(NODES[a][0]), np.array(NODES[b][0])
    ra, rb = max(NODES[a][1]), max(NODES[b][1])
    ab = Bp - A
    t = np.clip(((cen - A) @ ab) / max(ab @ ab, 1e-9), 0, 1)
    dist = np.linalg.norm(cen - (A + t[:, None] * ab), axis=1) / (ra + (rb - ra) * t)
    k = GROUP_NAMES.index(g)
    score[k] = np.minimum(score[k], dist)
owner = [GROUP_NAMES[i] for i in score.argmin(axis=0)]
for i, (x, y, z) in enumerate(cen):
    if owner[i] == "Torso" and z < 3.5:
        owner[i] = "Pelvis"  # bel ekleminin altı kökte kalır
    elif owner[i].endswith("Leg") and abs(x) < 0.25 and z > 3.15:
        owner[i] = "Pelvis"
for g in GROUP_NAMES + ["Pelvis"]:
    bm = bmesh.new()
    bm.from_mesh(body)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if owner[f.index] != g], context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    if bm.faces:
        add_bm(f"{g}_Skin", bm)
    else:
        bm.free()
bpy.data.meshes.remove(body)

for group, tip, dirn, ln, r in claws:
    cone(f"{group}_Nails", tip - dirn * 0.02, tip + dirn * ln, r, 0.002, segs=6)

# Önlükten kalan tek parça: belde yırtık bir paçavra
cloth("Pelvis_Gown", lerp_profile([(3.72, 0.29, 0.22), (3.35, 0.4, 0.3), (2.75, 0.44, 0.36)], 5), segs=64, jag=0.3, folds=0.12,
      holes=[(0.0, 3.0, 0.75, 0.55), (math.pi, 3.0, 0.75, 0.55), (math.radians(265), 2.85, 0.12, 0.3), (math.radians(105), 2.95, 0.15, 0.25)], thickness=0.02)
# Sağ bilekte hasta bilekliği
cloth("RightArm_Band", [(2.62, 0.062, 0.052), (2.5, 0.06, 0.05)], center=(-1.095, -0.105), segs=16, jag=0.0, thickness=0.012)

###########################################################################
# Baş: kel, arkaya uzayan kafatası; aşağı sarkmış alt çene, uzun açık ağız, iğne gibi dişler; gözler sargılı
###########################################################################
HC = Vector((0, -0.48, 6.95))
SKULL_ROT = Euler((0.5, 0, 0)).to_matrix()


def skull():
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=60, v_segments=44, radius=1.0)
    for v in bm.verts:
        x, y, u = v.co
        front = 1 - smoothstep(-0.5, 0.2, y)
        sx = 0.25 * (1 - 0.28 * front * smoothstep(0.1, -1.0, u))  # yüz aşağı doğru daralır
        v.co = SKULL_ROT @ Vector((x * sx * 1.25, y * 0.53, u * 0.36)) + HC + Vector((0, 0.12, 0.15))
    # ağız açıklığı: kafatasının ön-altı açık
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=HC + Vector((0, -0.12, -0.17)), plane_no=Vector((0, -0.55, -1)).normalized(), clear_outer=True)
    me = bpy.data.meshes.new("skull")
    bm.to_mesh(me)
    bm.free()
    return me


head = skull()
bvh = BVHTree.FromPolygons([v.co.copy() for v in head.vertices], [tuple(p.vertices) for p in head.polygons])


def surface(origin, direction):
    return bvh.ray_cast(Vector(origin), Vector(direction).normalized(), 3.0)[0]


sockets = [surface(HC, (0.34 * s, -1, 0.18)) for s in (1, -1)]
temples = [surface(HC, (1 * s, -0.4, 0.35)) for s in (1, -1)]
cheeks = [surface(HC, (0.75 * s, -1, -0.05)) or HC + Vector((0.2 * s, -0.3, -0.05)) for s in (1, -1)]


def skull_relief(p):
    d = 0.0
    for s in range(2):
        d -= 0.085 * g3(p, sockets[s], 0.095)  # derin göz çukurları
        d -= 0.04 * g3(p, temples[s], 0.12)
        d += 0.025 * g3(p, cheeks[s] + Vector((0, 0, 0.05)), 0.06)  # elmacık
        d -= 0.03 * g3(p, cheeks[s] - Vector((0, 0, 0.07)), 0.07)
    d += 0.35 * dry_skin(p)
    return d


sculpt(head, skull_relief)
bvh = BVHTree.FromPolygons([v.co.copy() for v in head.vertices], [tuple(p.vertices) for p in head.polygons])
eye_z = sum(s.z for s in sockets) / 2
eye_y = sum(s.y for s in sockets) / 2

# alt çene: kafatasının altından aşağı-öne sarkar (üstü açık oluk)
JAW_ROT = Euler((0.8, 0, 0)).to_matrix()
JAW_C = HC + Vector((0, -0.1, -0.38))
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=28, radius=1.0)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > 0.05], context="VERTS")
for v in bm.verts:
    x, y, z = v.co
    v.co = JAW_C + JAW_ROT @ Vector((x * 0.17 * (1 - 0.35 * smoothstep(0.2, -1, y)), y * 0.29, z * 0.11))
jaw_edge = [v.co.copy() for v in bm.verts if any(e.is_boundary for e in v.link_edges)]
me = bpy.data.meshes.new("jaw")
bm.to_mesh(me)
bm.free()
add_mesh("Head_Skin", evaluate(me, [("SOLIDIFY", {"thickness": 0.02, "offset": -1.0})]))
bpy.data.meshes.remove(me)

skull_edge = []
bm = bmesh.new()
bm.from_mesh(head)
skull_edge = [v.co.copy() for v in bm.verts if any(e.is_boundary for e in v.link_edges)]
bm.free()
add_mesh("Head_Skin", decimate(evaluate(head.copy(), [("SOLIDIFY", {"thickness": 0.02, "offset": -1.0})]), 5000))

# ağzın içi: karanlık boğaz
sphere("Head_Mouth", HC + Vector((0, 0.0, -0.24)), (0.17, 0.19, 0.22), rot=(0.65, 0, 0), segs=(24, 16))
# göz çukurlarının dibi karanlık (sargının yırtığından görünür)
sphere("Head_Mouth", sockets[1] + (HC - sockets[1]).normalized() * 0.1, (0.05, 0.03, 0.045), segs=(12, 8))


def front_edge(points, cy):
    pts = [p for p in points if p.y < cy]
    return sorted(pts, key=lambda p: p.x)


# dişler: iğne gibi, uzun, düzensiz
up_dir = Vector((0, 0, -1))
last = None
for p in front_edge(skull_edge, HC.y - 0.02):
    if last is not None and (p - last).length < 0.032:
        continue
    last = p
    if random.random() < 0.15:
        continue
    base = p + Vector((0, 0.012, 0.012))
    cone("Head_Teeth", base, base + up_dir * random.uniform(0.07, 0.15) + Vector((0, random.uniform(0, 0.03), 0)), random.uniform(0.01, 0.016), 0.0015, segs=5)
jaw_up = JAW_ROT @ Vector((0, 0, 1))
last = None
for p in front_edge(jaw_edge, JAW_C.y + 0.05):
    if last is not None and (p - last).length < 0.034:
        continue
    last = p
    if random.random() < 0.2:
        continue
    base = p - jaw_up * 0.01
    cone("Head_Teeth", base, base + jaw_up * random.uniform(0.05, 0.11) + Vector((random.uniform(-0.01, 0.01), 0, 0)), random.uniform(0.01, 0.015), 0.0015, segs=5)
# ağzın yanlarında çeneler arasında gerilmiş deri lifleri
for s in (1, -1):
    ups = sorted([p for p in skull_edge if p.x * s > 0.08], key=lambda p: -abs(p.x))[:6]
    lows = sorted([p for p in jaw_edge if p.x * s > 0.06], key=lambda p: -abs(p.x))[:6]
    for k in range(min(3, len(ups), len(lows))):
        a, b = ups[k * 2], lows[k * 2]
        mid = (a + b) / 2 + Vector((0.01 * s, 0, -0.02))
        tube("Head_Skin", [a, mid, b], [0.01, 0.006, 0.01], segs=5)

# Sargı: göz çukurlarına çökmüş, arkaya doğru yükselen turlar
wrinkle = lambda p: 0.004 * noise.noise(p * 16)
K = 0.15  # arkaya doğru yükselme
bands = [
    (0.01, eye_z - 0.11, eye_z + 0.08, 0.0, True),
    (0.022, eye_z + 0.04, eye_z + 0.14, 0.25, False),
    (0.03, eye_z - 0.13, eye_z - 0.03, -0.3, False),
]
tear_eye = sockets[1]
for off, lo, hi, roll, torn in bands:
    planes = [((0, eye_y, hi), (-roll, -K, 1)), ((0, eye_y, lo), (roll, K, -1))]
    tear = (lambda c: (c - tear_eye).length < 0.045 + 0.015 * noise.noise(c * 30)) if torn else None
    add_mesh("Head_Bandage", decimate(shell(head, off, 0.011, planes=planes, tear=tear, push=wrinkle), 900))
back = surface(HC + Vector((0, 0, 0.12)), (0, 1, 0.3))
if back:
    tube("Head_Bandage", [back, back + Vector((0.05, 0.08, -0.2)), back + Vector((0.03, 0.1, -0.45)), back + Vector((0.07, 0.08, -0.7))], [0.045, 0.04, 0.035, 0.025], segs=6, flat=0.35)
    tube("Head_Bandage", [back + Vector((-0.04, 0, 0.02)), back + Vector((-0.08, 0.07, -0.15)), back + Vector((-0.06, 0.1, -0.35))], [0.04, 0.035, 0.025], segs=6, flat=0.35)

# Sargının altından yanağa süzülen kan
for e in sockets:
    for dx in (-0.02, 0.015):
        pts, rads = [], []
        for k in range(8):
            z = eye_z - 0.12 - k * 0.035
            hit = bvh.find_nearest(Vector((e.x + dx + 0.008 * math.sin(k * 1.7), e.y - 0.2, z)))
            if hit[0] is None:
                break
            pts.append(hit[0] + hit[1] * 0.006)
            rads.append(0.011 * (1 - k / 9))
        if len(pts) > 2:
            tube("Head_Blood", pts, rads, segs=5)
# sargıda kan lekesi
add_mesh("Head_Blood", shell(head, 0.024, 0.003, keep=lambda c: any((c - e).length < 0.07 + 0.02 * noise.noise(c * 25) for e in sockets) and (c - tear_eye).length > 0.05, subdiv=1))
bpy.data.meshes.remove(head)
###########################################################################
# Nesneleri oluştur
###########################################################################
materials = {}


def material(kind):
    if kind not in materials:
        m = bpy.data.materials.new(kind)
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (*COLORS[kind], 1)
            bsdf.inputs["Roughness"].default_value = {"Teeth": 0.5, "Blood": 0.35}.get(kind, 1.0)
            if kind not in ("Teeth", "Blood") and "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.15  # mat, parlamaz
        materials[kind] = m
    return materials[kind]


def box_uv(me, scale=1.0):
    """Kutu izdüşümüyle UV: Roblox malzemesinin (deride beton, kumaşta dokuma) pürüzü yüzeye otursun."""
    bm = bmesh.new()
    bm.from_mesh(me)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        a, b = [i for i in range(3) if i != ax]
        for loop in f.loops:
            co = loop.vert.co
            loop[uv].uv = (co[a] * scale, co[b] * scale)
    bm.to_mesh(me)
    bm.free()


skin_tex = bpy.data.textures.new("wrinkles", "CLOUDS")
skin_tex.noise_scale = 0.1
skin_tex.noise_depth = 3

objects = []
for name, bm in sorted(parts.items()):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    kind = name.split("_")[1]
    if kind == "Skin":
        # Buruşuk, kurumuş deri
        new = evaluate(me, [("DISPLACE", {"texture": skin_tex, "strength": 0.012, "texture_coords": "GLOBAL", "mid_level": 0.5})])
        bpy.data.meshes.remove(me)
        me = new
        me.name = name
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    box_uv(me)
    me.materials.append(material(kind))
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    objects.append(ob)

# İşaretler (oyun kodu bunlardan ölçüyü, yönü ve eklemleri okur)
markers = dict(JOINTS)
markers["Origin"] = (0, 0, 0)
markers["RootPoint"] = (0, 0, HIP)
markers["Front"] = (0, -1, 0)
markers["HeadCenter"] = tuple(HC)
for name, pos in markers.items():
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=0.06)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(Vector(pos)), verts=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    ob["marker"] = True

tris = {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objects}
print("Parçalar ve üçgen sayıları:")
for name, n in tris.items():
    print(f"  {name}: {n}")
print("Toplam üçgen:", sum(tris.values()))

bpy.ops.export_scene.fbx(
    filepath=os.path.join(OUT, "Hunter.fbx"),
    object_types={"MESH"},
    use_mesh_modifiers=True,
    axis_forward="-Z",
    axis_up="Y",
    apply_unit_scale=True,
    mesh_smooth_type="FACE",
    add_leaf_bones=False,
)
print("FBX yazıldı:", os.path.join(OUT, "Hunter.fbx"))

###########################################################################
# Önizleme resimleri (fener ışığında, karanlık koridor havası; oyundaki gibi kambur duruş)
###########################################################################
if RENDER:
    import addon_utils
    addon_utils.enable("cycles", default_set=True)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = int(os.environ.get("WARD13_SAMPLES", "64"))
    scene.cycles.use_denoising = True
    for name in markers:
        bpy.data.objects[name].hide_render = True
    world = bpy.data.worlds.new("w")
    world.color = (0.0008, 0.001, 0.0012)
    scene.world = world
    floor_me = bpy.data.meshes.new("floor")
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=12)
    bm.to_mesh(floor_me)
    bm.free()
    floor = bpy.data.objects.new("floor", floor_me)
    fm = bpy.data.materials.new("floor")
    fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.055, 0.05, 1)
    floor_me.materials.append(fm)
    scene.collection.objects.link(floor)

    def light(kind, loc, energy, color=(1, 0.95, 0.85), size=1.0, target=(0, 0, 4.5), spot=None):
        ld = bpy.data.lights.new(kind, kind)
        ld.energy = energy
        ld.color = color
        if kind == "AREA":
            ld.size = size
        if spot:
            ld.spot_size = spot
            ld.spot_blend = 0.6
        ob = bpy.data.objects.new(kind, ld)
        ob.location = loc
        d = Vector(target) - Vector(loc)
        ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(ob)

    light("SPOT", (1.2, -7, 4.2), 1500, spot=math.radians(38))  # fener
    light("AREA", (-3, 3, 7), 260, color=(0.6, 0.75, 1.0), size=3)  # arkadan soğuk ışık
    light("POINT", (0, -1.4, 6.3), 2, color=(1, 0.35, 0.25))  # yüzde hafif kırmızı

    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    scene.render.film_transparent = False

    def rot_about(point, euler):
        p = Vector(point)
        return Matrix.Translation(p) @ Euler(euler).to_matrix().to_4x4() @ Matrix.Translation(-p)

    def pose(on):
        """Oyundaki duruş: belden öne kambur, baş kalkık ve yana eğik, kollar sarkık."""
        waist = rot_about(JOINTS["J_Waist"], (math.radians(22), 0, 0)) if on else Matrix()
        neck = waist @ rot_about(JOINTS["J_Neck"], (math.radians(-20), math.radians(10), 0)) if on else Matrix()
        for ob in objects:
            group = ob.name.split("_")[0]
            if group == "Torso":
                ob.matrix_world = waist
            elif group == "Head":
                ob.matrix_world = neck
            elif group in ("LeftArm", "RightArm"):
                j = JOINTS["J_" + group.replace("Arm", "Shoulder")]
                ob.matrix_world = waist @ rot_about(j, (math.radians(-6), 0, 0)) if on else Matrix()
            else:
                ob.matrix_world = Matrix()

    def shot(file, loc, target, lens=50, res=(900, 1200)):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam.location = loc
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        cam_data.lens = lens
        scene.render.filepath = os.path.join(OUT, file)
        bpy.ops.render.render(write_still=True)

    pose(True)
    if "front" in SHOTS:
        shot("hunter_front.png", (0, -11, 4.0), (0, 0, 3.8), lens=45)
    if "34" in SHOTS:
        shot("hunter_34.png", (6.5, -8.5, 4.8), (0, 0, 3.8), lens=45)
    if "side" in SHOTS:
        shot("hunter_side.png", (11, 0, 4.0), (0, 0, 3.8), lens=45)
    if "low" in SHOTS:
        shot("hunter_low.png", (1.8, -5.2, 1.0), (0, -0.6, 4.6), lens=22)
    pose(False)
    if "face" in SHOTS:
        shot("hunter_face.png", (0.9, -3.3, 6.95), (0, -0.55, 6.75), lens=55, res=(900, 900))
    print("Önizlemeler:", OUT)
