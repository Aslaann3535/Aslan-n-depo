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
#   İşaretler: Origin (yer), RootPoint (kalça yüksekliği), Front (ön), J_<eklem> (eklem yerleri).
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
SHOTS = [s for s in os.environ.get("WARD13_SHOTS", "front,34,side,face").split(",") if s]
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# Renkler sadece önizleme için (oyunda kod verir)
COLORS = {
    "Skin": (0.27, 0.3, 0.24),
    "Gown": (0.2, 0.23, 0.24),
    "Bandage": (0.58, 0.55, 0.45),
    "Blood": (0.11, 0.012, 0.008),
    "Mouth": (0.03, 0.005, 0.006),
    "Teeth": (0.5, 0.44, 0.3),
    "Nails": (0.08, 0.07, 0.05),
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


def sculpt(me, fn):
    """Her noktayı kendi normali yönünde fn(konum) kadar iter (kabartma / çukur)."""
    n = len(me.vertices)
    co = [0.0] * (3 * n)
    nor = [0.0] * (3 * n)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", nor)
    for i in range(n):
        p = Vector(co[3 * i:3 * i + 3])
        d = fn(p)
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
# Bacaklar: sıska uyluk, kemikli diz, ince baldır, çıplak uzun ayaklar
###########################################################################
for side, group in ((1, "LeftLeg"), (-1, "RightLeg")):
    x = 0.42 * side
    pts = [
        (x, 0.0, 3.42),  # 0 kalça
        (x * 1.02, -0.03, 3.0),
        (x * 1.03, -0.07, 2.5),
        (x * 1.04, -0.12, 2.06),
        (x * 1.05, -0.16, 1.86),  # 4 diz
        (x * 1.05, -0.11, 1.66),
        (x * 1.06, 0.02, 1.4),  # baldır kası
        (x * 1.065, 0.03, 0.9),
        (x * 1.07, 0.06, 0.32),  # 8 bilek
        (x * 1.07, 0.14, 0.1),  # topuk
        (x * 1.07, -0.18, 0.08),
        (x * 1.07, -0.42, 0.065),  # 11 parmak kökü
    ]
    radii = [0.25, 0.2, 0.15, 0.11, (0.13, 0.12), 0.105, (0.11, 0.125), 0.08, 0.065, (0.085, 0.075), (0.115, 0.05), (0.12, 0.04)]
    edges = chain(range(9)) + [(8, 9), (8, 10), (10, 11)]
    for t in range(5):
        tx = x * 1.07 + (t - 2) * 0.05 * side
        ln = 0.2 - abs(t - 1.2) * 0.03
        i0 = len(pts)
        pts += [(tx, -0.5, 0.06), (tx * 1.0 + (t - 2) * 0.01 * side, -0.44 - ln, 0.04)]
        radii += [0.026, 0.019]
        edges += [(11, i0), (i0, i0 + 1)]
        sphere(f"{group}_Nails", (tx + (t - 2) * 0.01 * side, -0.43 - ln, 0.062), (0.018, 0.022, 0.006), segs=(8, 6))
    add_mesh(f"{group}_Skin", skin_mesh(pts, edges, radii))
    # bilekte kir
    cloth(f"{group}_Dirt", [(0.42, 0.074, 0.074), (0.33, 0.078, 0.078), (0.22, 0.09, 0.09)], center=(x * 1.07, 0.06), segs=14, jag=0.06, thickness=0.008)

###########################################################################
# Kalça ve önlüğün eteği (kök parçaya bağlı, bacaklarla sallanmaz)
###########################################################################
add_mesh("Pelvis_Skin", skin_mesh([(0.42, 0, 3.4), (0, 0, 3.55), (-0.42, 0, 3.4)], [(0, 1), (1, 2)], [0.26, (0.35, 0.25), 0.26]))
cloth("Pelvis_Gown", lerp_profile([(4.08, 0.42, 0.33), (3.4, 0.55, 0.42), (2.5, 0.64, 0.48)], 6), segs=56, jag=0.42, folds=0.07,
      holes=[(math.radians(115), 2.95, 0.28, 0.16), (math.radians(300), 3.15, 0.18, 0.18), (math.radians(230), 2.75, 0.15, 0.12)])

###########################################################################
# Gövde: deri kemiğe yapışmış; kaburgalar, köprücük, omurga deriye işlenmiş
###########################################################################
torso_pts = [
    (0, 0.0, 3.5),
    (0, 0.03, 4.2),  # karın (içe çökük)
    (0, 0.0, 4.95),  # göğüs
    (0, 0.02, 5.6),
    (0, 0.05, 6.05),  # boyun dibi
    (0.92, 0.02, 5.84),  # omuzlar (düşük, sarkık)
    (-0.92, 0.02, 5.84),
]
torso_r = [(0.31, 0.23), (0.26, 0.18), (0.42, 0.28), (0.45, 0.27), (0.16, 0.14), 0.14, 0.14]
torso = skin_mesh(torso_pts, chain(range(5)) + [(3, 5), (3, 6)], torso_r, levels=4)


def torso_relief(p):
    x, y, z = p
    ang = math.degrees(math.atan2(x, -y))  # 0 = ön, ±180 = arka
    a = abs(ang)
    d = 0.0
    # kaburgalar: önden yanlara, yanlarda daha yüksek; alttakiler ortada buluşmaz (kaburga yayı)
    if a < 115 and 4.1 < z < 5.85:
        fade = 1 - smoothstep(85, 115, a)
        for i in range(7):
            gap = max(0, 5 - i) * 9  # alt kaburgalar ortada açık
            if a < gap:
                continue
            zi = 4.42 + i * 0.19 + 0.16 * (a / 90) ** 1.5
            d += 0.034 * bump(z - zi, 0.045) * fade * smoothstep(gap, gap + 12, a)
        d -= 0.012 * fade  # kaburga araları çökük
    # göğüs kemiği
    if a < 20 and 4.95 < z < 5.8:
        d += 0.02 * bump(a, 7)
    # çökük karın
    if a < 90:
        d -= 0.055 * smoothstep(3.75, 4.0, z) * (1 - smoothstep(4.25, 4.5, z)) * (1 - smoothstep(50, 90, a))
    # köprücük kemikleri
    if y < 0 and 5.7 < z < 6.05:
        ax = abs(x)
        if 0.05 < ax < 0.85:
            zc = 5.83 + 0.09 * ax
            d += 0.045 * bump(z - zc, 0.035)
    # omurga ve kürek kemikleri
    if a > 150 and 3.7 < z < 5.95:
        d += 0.03 * max(0, math.cos((z - 3.7) / 0.21 * 2 * math.pi)) * bump(x, 0.04)
    if y > 0:
        for s in (1, -1):
            dx, dz = (x - 0.3 * s) / 0.2, (z - 5.35) / 0.28
            r = dx * dx + dz * dz
            if r < 1:
                d += 0.04 * (1 - r) ** 0.5
    return d


gown_src = torso.copy()  # önlük düz gövdeden çıkar (kaburgalar görünmesin)
sculpt(torso, torso_relief)
add_mesh("Torso_Skin", decimate(torso, 5500))

# Önlüğün üstü: omuzlara oturur, aşağı doğru bol sarkar, önü yırtık (kaburgalar görünür)
gown = shell(
    gown_src, 0.045, 0.025,
    planes=[((0.8, 0, 0), (1, 0, 0)), ((-0.8, 0, 0), (-1, 0, 0)), ((0, 0, 3.9), (0, 0, -1))],
    tear=lambda c: (
        (c.x * c.x + (c.y - 0.03) ** 2 < 0.06 and c.z > 5.75)  # yaka
        or (c.y < 0 and (((c.x + 0.06) / 0.25) ** 2 + ((c.z - 4.95) / 0.5) ** 2) < 1 + 0.9 * noise.noise(c * 4.5))  # önde büyük yırtık
        or (c.y < 0 and abs(c.x - 0.22 + 0.04 * math.sin(c.z * 9)) < 0.025 and 4.0 < c.z < 4.75)  # dikey yırtık
        or noise.noise(c * 2.6 + Vector((7, 1, 3))) > 0.48  # küçük delikler
        or (c.z < 4.2 and noise.noise(c * 5) > -0.05)  # alt kenar tırtıklı
        or (c.y > 0.1 and abs(c.x) < 0.1 + 0.05 * noise.noise(c * 6))  # arkası açık (önlük bağcıkları)
    ),
    push=lambda p: min(0.15, max(0.0, 4.95 - p.z) * 0.16) + 0.018 * math.sin(math.atan2(p.x, p.y) * 7 + p.z * 2) * smoothstep(5.2, 4.4, p.z),
)
bpy.data.meshes.remove(gown_src)
add_mesh("Torso_Gown", decimate(gown, 3500))

###########################################################################
# Baş: uzun kafatası, dar çene, çökük şakak ve yanaklar, sargılı gözler, kulaklara kadar yırtık ağız
###########################################################################
HEAD_C = Vector((0, -0.08, 6.88))


def head_mesh():
    """Elipsoitten kafatası: aşağı doğru daralan uzun çene, öne çıkık yüz, büyük ense."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=72, v_segments=54, radius=1.0)
    for v in bm.verts:
        x, y, u = v.co
        front = 1 - smoothstep(-0.4, 0.3, y)  # 1 = yüz tarafı
        sx = 0.29 * (1 - 0.45 * smoothstep(0.15, -1.0, u))  # çene doğru daralır
        sy = 0.36 * (1 + 0.1 * (1 - front) * bump(u - 0.15, 0.6) + 0.1 * front * smoothstep(0.0, -0.8, u))
        sz = 0.53
        p = Vector((x * sx, y * sy, u * sz))
        if u < -0.6:  # sivri çene öne-aşağı
            p.y -= 0.05 * front * smoothstep(-0.6, -1.0, u)
        v.co = p + HEAD_C
    me = bpy.data.meshes.new("head")
    bm.to_mesh(me)
    bm.free()

    def g(p, c, r):
        return math.exp(-((p - Vector(c)).length_squared / (r * r)))

    def relief(p):
        d = 0.0
        for s in (1, -1):
            d += 0.03 * g(p, (0.2 * s, -0.36, 6.76), 0.07)  # elmacık kemiği
            d -= 0.055 * g(p, (0.2 * s, -0.33, 6.58), 0.1)  # çökük yanak
            d -= 0.045 * g(p, (0.27 * s, -0.22, 6.97), 0.1)  # çökük şakak
            d += 0.025 * g(p, (0.17 * s, -0.12, 6.45), 0.07)  # çene köşesi
            d -= 0.02 * g(p, (0.12 * s, -0.45, 6.89), 0.06)  # göz çukuru (sargı hafif çöker)
        d += 0.012 * g(p, (0, -0.47, 6.98), 0.08)  # kaş kemiği
        return d

    sculpt(me, relief)
    return me


head = head_mesh()
head_bvh = BVHTree.FromPolygons([v.co.copy() for v in head.vertices], [tuple(p.vertices) for p in head.polygons])


def surface(origin, direction):
    hit = head_bvh.ray_cast(Vector(origin), Vector(direction).normalized(), 2.0)
    return hit[0]


# Boyun: ince, kirişleri belirgin, ensede omur çıkıntısı
add_mesh("Head_Skin", skin_mesh([(0, 0.03, 5.9), (0, -0.01, 6.25), (0, -0.06, 6.62)], chain(range(3)), [0.14, 0.12, 0.14], levels=2))
for s in (1, -1):
    tube("Head_Skin", [(0.17 * s, -0.06, 6.6), (0.115 * s, -0.08, 6.3), (0.05 * s, -0.13, 5.98)], [0.02, 0.026, 0.024], segs=8)  # boyun kirişi
    tube("Head_Skin", [(0.07 * s, 0.07, 6.5), (0.075 * s, 0.1, 6.0)], [0.02, 0.025], segs=8)

# Ağız: kafanın yüzeyini takip eden, kulaktan kulağa yırtık; ortası açık, uçları incelir
mouth = []  # (yüzey noktası, dışa yön, açıklık)
for k in range(27):
    t = k / 26
    a = math.radians(-163 + t * 146)
    z = 6.55 + 0.08 * abs(2 * t - 1) ** 1.5
    d = Vector((math.cos(a), math.sin(a), 0))
    p = surface((0, -0.1, z), d)
    if p is None:
        continue
    mouth.append((p, d, 0.012 + 0.058 * (1 - abs(2 * t - 1)) ** 1.2))
tube("_Cutter", [p - d * 0.02 for p, d, _ in mouth], [r for _, _, r in mouth], segs=12, flat=2.2)
for s in (1, -1):
    tube("_Cutter", [(0.028 * s, -0.62, 6.74), (0.025 * s, -0.42, 6.77)], 0.019, segs=6)  # burun yok, sadece delikler
me_cut = bpy.data.meshes.new("cut")
parts.pop("_Cutter").to_mesh(me_cut)
cut_ob = bpy.data.objects.new("cut", me_cut)
scene.collection.objects.link(cut_ob)
carved = evaluate(head.copy(), [("BOOLEAN", {"object": cut_ob, "operation": "DIFFERENCE", "solver": "EXACT", "use_self": True, "use_hole_tolerant": True})])
bpy.data.objects.remove(cut_ob)
add_mesh("Head_Skin", decimate(carved, 5000))

# Ağzın içi karanlık (kesiğin dibinde), dişler kesiğin kenarlarında: düzensiz, eksik, eğri
tube("Head_Mouth", [p - d * (0.02 + r * 1.25) for p, d, r in mouth], [r * 0.9 for _, _, r in mouth], segs=10, flat=1.3)
for s in (1, -1):
    sphere("Head_Mouth", (0.026 * s, -0.43, 6.77), (0.02, 0.03, 0.022), segs=(8, 6))
for p, d, r in mouth[1:-1]:
    for upper in (True, False):
        if random.random() < 0.2:
            continue  # eksik diş
        sgn = 1 if upper else -1
        base = p - d * 0.025 + Vector((0, 0, sgn * r * 0.85))
        h = r * random.uniform(0.7, 1.35) * (1.0 if upper else 0.85)
        tilt = d * random.uniform(-0.005, 0.02) + Vector((random.uniform(-0.01, 0.01), 0, 0))
        cone("Head_Teeth", base, base + Vector((0, 0, -sgn * h)) + tilt, random.uniform(0.012, 0.021), 0.002, segs=5)

# Sargı: gözlerin üstünden sıkıca sarılı şerit (önde aşağıda, arkada yukarıda), üstünde ikinci tur,
# tepeden çapraz geçen bir şerit ve arkada sarkan uçlar
wrinkle = lambda p: 0.005 * noise.noise(p * 16)
bands = [
    # (kalınlık katmanı, alt düzlem, üst düzlem): düzlemler (nokta, normal)
    (0.012, ((0, 0, 6.84), (0, 0.14, -1)), ((0, 0, 6.97), (0, -0.14, 1))),  # gözlerin üstü
    (0.026, ((0, 0, 6.93), (0.15, 0.25, -1)), ((0, 0, 7.04), (-0.15, -0.25, 1))),  # alına çapraz
    (0.04, ((0, 0, 6.78), (-0.2, 0.05, -1)), ((0, 0, 6.87), (0.2, -0.05, 1))),  # bir göze kayan tur
    (0.03, ((0, 0, 7.02), (0.05, -0.35, -1)), ((0, 0, 7.12), (-0.05, 0.35, 1))),  # alnın üstü
]
for off, lo, hi in bands:
    add_mesh("Head_Bandage", decimate(shell(head, off, 0.012, planes=[lo, hi], push=wrinkle), 800))
# tepeden çapraz geçen şerit
add_mesh("Head_Bandage", decimate(shell(head, 0.022, 0.012, planes=[((0.06, 0, 0), (1, 0, 0.3)), ((-0.06, 0, 0), (-1, 0, -0.3)), ((0, 0, 6.93), (0, 0, -1))], push=wrinkle), 800))
tube("Head_Bandage", [(0.07, 0.3, 7.0), (0.11, 0.4, 6.78), (0.09, 0.43, 6.5), (0.13, 0.41, 6.22)], [0.05, 0.045, 0.04, 0.03], segs=6, flat=0.35)
tube("Head_Bandage", [(-0.05, 0.3, 7.02), (-0.1, 0.39, 6.84), (-0.07, 0.42, 6.64)], [0.045, 0.04, 0.03], segs=6, flat=0.35)

# Göz yerlerinden sızan kan: sargının üstünde leke, altından yanağa inen damlalar
eyes = []
for s in (1, -1):
    p = surface((0.12 * s, -0.1, 6.92), (0, -1, 0))
    eyes.append(p)


def stain(c):
    for e in eyes:
        dx, dz = c.x - e.x, c.z - e.z
        if c.y < -0.2 and dx * dx + dz * dz < (0.06 + 0.018 * noise.noise(c * 22)) ** 2:
            return True
        # damla: gözün altından aşağı ince iz
        if c.y < -0.2 and abs(dx - 0.012 * math.sin(dz * 30)) < 0.012 and e.z - 0.26 < c.z < e.z:
            return True
    return False




def on_band(p):
    """Leke, o noktadaki en üst sargı katmanının üstüne çıkar."""
    top = 0.0
    for off, lo, hi in bands:
        inside = all((p - Vector(c)).dot(Vector(n)) <= 0 for c, n in (lo, hi))
        if inside:
            top = max(top, off + 0.012 + 0.002)
    return top


add_mesh("Head_Blood", shell(head, 0.003, 0.004, keep=stain, push=on_band, subdiv=1))
# kafada dikiş izi
for i in range(9):
    t = i / 8
    p = surface((0, -0.05, 6.95), (0.18 * math.sin(t * 2.5), -0.45 + 0.95 * t, 1.0))
    if p:
        cone("Head_Dirt", p + Vector((-0.04, 0, 0)), p + Vector((0.04, 0, 0)), 0.009, 0.009, segs=4)
bpy.data.meshes.remove(head)

###########################################################################
# Kollar: dizlere kadar uzun, kemikli dirsek, örümcek gibi uzun eğri parmaklar
###########################################################################
for side, group in ((1, "LeftArm"), (-1, "RightArm")):
    sx = 0.95 * side
    pts = [
        (sx, 0.0, 5.95),  # 0 omuz
        (sx * 1.03, 0.02, 5.6),  # omuz kası
        (sx * 1.06, 0.07, 5.0),
        (sx * 1.08, 0.11, 4.45),
        (sx * 1.09, 0.14, 4.22),  # 4 dirsek
        (sx * 1.1, 0.08, 3.95),
        (sx * 1.11, 0.0, 3.35),
        (sx * 1.12, -0.1, 2.72),  # 7 bilek
        (sx * 1.12, -0.15, 2.45),  # 8 avuç
    ]
    radii = [0.155, (0.13, 0.12), 0.085, 0.078, (0.095, 0.1), (0.1, 0.09), 0.068, (0.055, 0.045), (0.1, 0.042)]
    edges = chain(range(len(pts)))
    for f in range(4):
        off = (f - 1.5) * 0.06
        ln = 1.0 - abs(f - 1.3) * 0.12
        x0 = sx * 1.12 + off * side * 0.4
        y0 = -0.17 - off * 0.6
        seg = [
            (x0, y0, 2.3),
            (x0 + off * side * 0.1, y0 - 0.06 - off * 0.1, 2.3 - 0.28 * ln),
            (x0 + off * side * 0.15, y0 - 0.16 - off * 0.15, 2.3 - 0.52 * ln),
            (x0 + off * side * 0.18, y0 - 0.3 - off * 0.15, 2.3 - 0.68 * ln),
        ]
        i0 = len(pts)
        pts += seg
        radii += [0.03, 0.031, 0.026, 0.015]
        edges += [(8, i0), (i0, i0 + 1), (i0 + 1, i0 + 2), (i0 + 2, i0 + 3)]
        tip = Vector(seg[3])
        dirn = (tip - Vector(seg[2])).normalized()
        cone(f"{group}_Nails", tip - dirn * 0.02, tip + dirn * 0.07, 0.017, 0.003, segs=6)
    i0 = len(pts)
    thumb_x = sx * 1.12 - 0.06 * side
    pts += [(thumb_x, -0.24, 2.38), (thumb_x - 0.03 * side, -0.35, 2.17), (thumb_x - 0.04 * side, -0.42, 2.02)]
    radii += [0.034, 0.028, 0.017]
    edges += [(8, i0), (i0, i0 + 1), (i0 + 1, i0 + 2)]
    arm = skin_mesh(pts, edges, radii, levels=2)
    # Önlüğün yırtık kolu: omza oturur, aşağıda bollaşır
    sleeve = shell(
        arm, 0.05, 0.03,
        planes=[((0, 0, 5.22), (0, 0, -1)), ((0.8 * side, 0, 0), (-side, 0, 0))],
        tear=lambda c: c.z < 5.45 and noise.noise(c * 6 + Vector((side, 0, 0))) > -0.15,
        push=lambda p: max(0.0, 5.75 - p.z) * 0.12,
    )
    add_mesh(f"{group}_Gown", decimate(sleeve, 900))
    add_mesh(f"{group}_Skin", decimate(arm, 3500))
    if side < 0:
        # Sağ bilekte hasta bilekliği
        cloth("RightArm_Band", [(2.86, 0.068, 0.058), (2.74, 0.066, 0.056)], center=(sx * 1.12, -0.085), segs=16, jag=0.0, thickness=0.012)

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
            bsdf.inputs["Roughness"].default_value = {"Skin": 0.45, "Mouth": 0.3, "Teeth": 0.4, "Blood": 0.3}.get(kind, 0.9)
        materials[kind] = m
    return materials[kind]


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
        new = evaluate(me, [("DISPLACE", {"texture": skin_tex, "strength": 0.02, "texture_coords": "GLOBAL", "mid_level": 0.5})])
        bpy.data.meshes.remove(me)
        me = new
        me.name = name
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.materials.append(material(kind))
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    objects.append(ob)

# İşaretler (oyun kodu bunlardan ölçüyü, yönü ve eklemleri okur)
markers = dict(JOINTS)
markers["Origin"] = (0, 0, 0)
markers["RootPoint"] = (0, 0, HIP)
markers["Front"] = (0, -1, 0)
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
        waist = rot_about(JOINTS["J_Waist"], (math.radians(18), 0, 0)) if on else Matrix()
        neck = waist @ rot_about(JOINTS["J_Neck"], (math.radians(-12), math.radians(12), 0)) if on else Matrix()
        for ob in objects:
            group = ob.name.split("_")[0]
            if group == "Torso":
                ob.matrix_world = waist
            elif group == "Head":
                ob.matrix_world = neck
            elif group in ("LeftArm", "RightArm"):
                j = JOINTS["J_" + group.replace("Arm", "Shoulder")]
                ob.matrix_world = waist @ rot_about(j, (math.radians(-10), 0, 0)) if on else Matrix()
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
    pose(False)
    if "face" in SHOTS:
        shot("hunter_face.png", (0.9, -3.0, 6.9), (0, -0.2, 6.7), lens=55, res=(900, 900))
    print("Önizlemeler:", OUT)
