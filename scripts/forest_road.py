import bpy, time, random
import numpy as np
from math import sin, cos, pi, radians, sqrt
from mathutils import Vector, Matrix, noise, Euler
V = Vector; T0 = time.time(); random.seed(7)

class Rng:
    """Small stand-in for numpy.random, using Python's own generator."""
    def _fill(self, fn, size):
        shape = size if isinstance(size, tuple) else (size,)
        return np.array([fn() for _ in range(int(np.prod(shape)))]).reshape(shape)
    def uniform(self, a, b, size): return self._fill(lambda: random.uniform(a, b), size)
    def normal(self, m, s, size): return self._fill(lambda: random.gauss(m, s), size)
    def integers(self, a, b, size): return self._fill(lambda: random.randrange(a, b), size)
    def choice(self, seq, size): return self._fill(lambda: random.choice(seq), size)
    def gamma(self, k, t, size): return self._fill(lambda: random.gammavariate(k, t), size)
rng = Rng()

if bpy.context.mode != 'OBJECT': bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.ed.undo_push(message="Before forest road")
scene = bpy.context.scene
bpy.data.collections["Studio HD"].hide_viewport = bpy.data.collections["Studio HD"].hide_render = True
col = bpy.data.collections.new("Forest Road"); scene.collection.children.link(col)
tcol = bpy.data.collections.new("Trees"); col.children.link(tcol)

# ---- Materials
def base(n, rough):
    m = bpy.data.materials.new(n); m.use_nodes = True; nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED'); b.inputs["Roughness"].default_value = rough
    return m, nt, b
def noise_col(nt, b, scale, c1, c2, lo=.35, hi=.65, detail=8, stretch=(1,1,1)):
    tc = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = stretch
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = detail
    r = nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position = lo; r.color_ramp.elements[1].position = hi
    r.color_ramp.elements[0].color = (*c1,1); r.color_ramp.elements[1].color = (*c2,1)
    L = nt.links.new; L(tc.outputs['Object'], mp.inputs['Vector']); L(mp.outputs['Vector'], nz.inputs['Vector'])
    L(nz.outputs[0], r.inputs[0]); L(r.outputs[0], b.inputs['Base Color']); return mp, r
def bump(nt, b, mp, scale, strength, dist):
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale; nz.inputs['Detail'].default_value = 6
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = strength; bp.inputs['Distance'].default_value = dist
    nt.links.new(mp.outputs['Vector'], nz.inputs['Vector']); nt.links.new(nz.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
asph, nt, b = base("Forest Asphalt", .62); mp, _ = noise_col(nt, b, 1.6, (.06,.056,.05), (.17,.155,.135), .3, .7, 14); bump(nt, b, mp, 110, 1.0, .012)
gr = nt.nodes.new('ShaderNodeTexNoise'); gr.inputs['Scale'].default_value = 95; gr.inputs['Detail'].default_value = 4
gc = nt.nodes.new('ShaderNodeValToRGB'); gc.color_ramp.elements[0].position = .38; gc.color_ramp.elements[1].position = .62
gc.color_ramp.elements[0].color = (.45,.45,.45,1); gc.color_ramp.elements[1].color = (1.35,1.33,1.28,1)
mu = nt.nodes.new('ShaderNodeVectorMath'); mu.operation = 'MULTIPLY'; src = b.inputs['Base Color'].links[0].from_socket
nt.links.new(mp.outputs['Vector'], gr.inputs['Vector']); nt.links.new(gr.outputs[0], gc.inputs[0])
nt.links.new(src, mu.inputs[0]); nt.links.new(gc.outputs[0], mu.inputs[1]); nt.links.new(mu.outputs[0], b.inputs['Base Color'])
soil, nt, b = base("Forest Floor", .9); mp, _ = noise_col(nt, b, 9, (.03,.018,.01), (.16,.075,.03), .3, .7, 12); bump(nt, b, mp, 30, .8, .04)
bark, nt, b = base("Forest Bark", .9); mp, _ = noise_col(nt, b, 5, (.022,.02,.016), (.12,.11,.09), .35, .7, 8, (3,3,.5)); bump(nt, b, mp, 9, .8, .04)
def leafmat(n, trans):
    m, nt, b = base(n, .6); a = nt.nodes.new('ShaderNodeAttribute'); a.attribute_name = "LeafCol"
    t = nt.nodes.new('ShaderNodeBsdfTranslucent'); mx = nt.nodes.new('ShaderNodeMixShader'); mx.inputs[0].default_value = trans
    out = next(x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL'); L = nt.links.new
    L(a.outputs['Color'], b.inputs['Base Color']); L(a.outputs['Color'], t.inputs['Color'])
    L(b.outputs[0], mx.inputs[1]); L(t.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs['Surface']); return m
fallen, canopy = leafmat("Fallen Leaves", .15), leafmat("Tree Leaves", .5)

# ---- Road and ground. Car drives along +X; the road bends away behind it
HW = 4.6
def rc(x): return -1.8 + (-.014*(x+6)**2 if x < -6 else 0)
def slope(x): return -.028*(x+6) if x < -6 else 0
def edge(x, y): return abs(y-rc(x))/sqrt(1+slope(x)**2)
def mesh(n, v, f, m):
    me = bpy.data.meshes.new(n); me.from_pydata(v, [], f); me.update(); me.shade_smooth(); me.materials.append(m); return me
def put(n, me, c=col):
    o = bpy.data.objects.new(n, me); c.objects.link(o); return o
xs = [-50+i*.5 for i in range(161)]; v = []; f = []; W = 16
for x in xs:
    d = V((1, slope(x))).normalized()
    for j in range(W+1):
        u = -HW + 2*HW*j/W
        if j in (0, W): u += .18*noise.noise(V((x*.7, j, 3)))
        v.append((x - d.y*u, rc(x) + d.x*u, -.03 if j in (0, W) else .0))
for i in range(160):
    for j in range(W): a = i*(W+1)+j; f.append((a, a+W+1, a+W+2, a+1))
put("Asphalt Road", mesh("Asphalt Road", v, f, asph))
def gz(x, y):
    e = edge(x, y)-HW
    if e < 0: return -.05
    k = min(e/3, 1); return -.02 + k*(.12 + .28*noise.noise(V((x*.16, y*.16, 0))) + .07*noise.noise(V((x*.9, y*.9, 5))))
n = 220; v = [(-62+104*i/n, -42+104*j/n) for i in range(n+1) for j in range(n+1)]
v = [(x, y, gz(x, y)) for x, y in v]
f = [(i*(n+1)+j, (i+1)*(n+1)+j, (i+1)*(n+1)+j+1, i*(n+1)+j+1) for i in range(n) for j in range(n)]
put("Forest Ground", mesh("Forest Ground", v, f, soil))

# ---- Leaves, merged into single meshes with a colour per leaf
def leaves(n, P, R, S, C, m, detailed=True):
    if detailed:
        rows = [(-.5,.02),(-.28,.2),(0,.28),(.25,.19),(.5,.01)]
        T = np.array([[x, w*s, abs(s)*.10 + .22*x*x] for x, w in rows for s in (-1,0,1)])
        F = np.array([[r*3+c, r*3+3+c, r*3+4+c, r*3+1+c] for r in range(4) for c in range(2)])
    else:
        T = np.array([[-.5,0,0],[-.05,-.3,.06],[.5,0,0],[-.05,.3,.06]]); F = np.array([[0,1,2,3]])
    k, t = len(P), len(T)
    vv = (np.einsum('kij,tj->kti', R, T)*S[:,None,None] + P[:,None,:]).reshape(-1,3)
    ff = (F[None] + (np.arange(k)*t)[:,None,None]).reshape(-1,4)
    me = bpy.data.meshes.new(n); me.vertices.add(len(vv)); me.vertices.foreach_set("co", vv.ravel().astype(np.float32))
    me.loops.add(ff.size); me.loops.foreach_set("vertex_index", ff.ravel().astype(np.int32))
    me.polygons.add(len(ff)); me.polygons.foreach_set("loop_start", (np.arange(len(ff))*4).astype(np.int32)); me.update(calc_edges=True)
    at = me.color_attributes.new("LeafCol", 'FLOAT_COLOR', 'POINT')
    at.data.foreach_set("color", np.repeat(np.c_[C, np.ones(k)], t, 0).ravel().astype(np.float32))
    me.materials.append(m); me.validate(); return me
def rots(k, tilt):
    return np.array([np.array(Euler((random.gauss(0,tilt), random.gauss(0,tilt), random.uniform(0,2*pi))).to_matrix()) for _ in range(k)])
def pick(pal, k, var=.25): return np.clip(np.array(pal)[rng.integers(0,len(pal),k)]*rng.uniform(1-var,1+var,(k,1)), 0, 1)
autumn = [(.26,.10,.035),(.19,.07,.026),(.31,.14,.05),(.13,.05,.022),(.34,.17,.065),(.24,.085,.03),(.22,.10,.045),(.36,.20,.06)]
pts = []
def wheel(x, y): return any(abs(x-wx) < .22 and abs(abs(y)-.85) < .2 for wx in (1.33,-1.32))
while len(pts) < 70000:
    near = random.random() < .7
    x, y = (random.uniform(-6, 9.5), random.uniform(-7.5, 4)) if near else (random.uniform(-34, 12), random.uniform(-26, 18))
    e = edge(x, y)
    if e < HW:
        drift = noise.noise(V((x*.35, y*.9, 1)))*.5 + noise.noise(V((x*1.4, y*1.8, 9)))*.35
        dens = .42 + 1.6*drift + .55*max(0, (e-HW+1.6)/1.6)
        if random.random() > dens or wheel(x, y): continue
        z = .012 + random.random()*.02
    else: z = max(gz(x, y), -.02) + .02 + random.random()*.03
    pts.append((x, y, z))
k = len(pts); put("Fallen Leaves", leaves("Fallen Leaves", np.array(pts), rots(k,.28), rng.uniform(.03,.075,k), pick(autumn,k), fallen))
k = 110; P = np.c_[rng.uniform(-9,-1.5,k), rng.choice([-1,1],k)*rng.uniform(1.0,2.0,k), rng.gamma(1.6,.13,k)+.05]
put("Swirling Leaves", leaves("Swirling Leaves", P, rots(k,1.2), rng.uniform(.04,.08,k), pick(autumn,k), fallen))

# ---- Trees: six shapes, reused
green = [(.16,.21,.03),(.24,.28,.035),(.34,.34,.045),(.20,.25,.035),(.42,.32,.05),(.38,.19,.04)]
def tree(i):
    H = random.uniform(15, 20); r0 = random.uniform(.15, .27); v, f, tips = [], [], []
    ph = random.uniform(0, 6); bend = random.uniform(.15, .5)
    def ctr(t): return V((bend*sin(ph+t*3), bend*cos(ph*1.7+t*2.6), t*H)) - V((bend*sin(ph), bend*cos(ph*1.7), 0))
    def tube(path, rad, seg):
        s0 = len(v)
        for p, r in zip(path, rad):
            for a in range(seg): v.append((p.x+r*cos(2*pi*a/seg), p.y+r*sin(2*pi*a/seg), p.z))
        for a in range(len(path)-1):
            for b in range(seg): c = (b+1)%seg; f.append((s0+a*seg+b, s0+a*seg+c, s0+(a+1)*seg+c, s0+(a+1)*seg+b))
    T = [j/24 for j in range(25)]; tube([ctr(t) for t in T], [r0*((1-t)**.75*.95+.04) + r0*.6*max(0,1-t*25) for t in T], 14)
    for _ in range(28):
        t = random.uniform(.17, .97); p = ctr(t); a = random.uniform(0, 2*pi); L = random.uniform(1.2, 3.4)*(1.15-t*.6)
        d = V((cos(a), sin(a), random.uniform(.25, .9))).normalized(); path = [p]
        for s in range(6):
            d = (d + V((random.gauss(0,.14), random.gauss(0,.14), random.gauss(-.02,.1)))).normalized(); path.append(path[-1]+d*L/6)
            if s > 1: tips.append(path[-1])
        tube(path, [r0*.26*(1-t*.6)*(1-s/7) for s in range(7)], 6)
    trunk = mesh(f"Tree Trunk {i}", v, f, bark)
    k = 4600; c = np.array([tips[j] for j in rng.integers(0, len(tips), k)]); P = c + rng.normal(0, 1, (k,3))*np.array([.55,.55,.28])
    return trunk, leaves(f"Tree Leaves {i}", P, rots(k,.5), rng.uniform(.09,.17,k), pick(green,k,.35), canopy, False)
kinds = [tree(i+1) for i in range(6)]; spots = []
def plant(count, gap, margin, smin, smax, lim=(-52,14,-26,44)):
    tries = made = 0
    while made < count and tries < 60000:
        tries += 1; x, y = random.uniform(lim[0],lim[1]), random.uniform(lim[2],lim[3])
        if edge(x,y) < HW+margin or (x > -3 and y < -8 and random.random() < .5): continue
        if any((x-a)**2+(y-b)**2 < gap*gap for a, b in spots): continue
        spots.append((x,y)); made += 1; tr, lf = random.choice(kinds); s = random.uniform(smin,smax)
        o = put("Tree", tr, tcol); o.location = (x, y, gz(x,y)-.08); o.scale = (s,)*3; o.rotation_euler = (0,0,random.uniform(0,2*pi))
        l = put("Tree Crown", lf, tcol); l.parent = o
    return made
nt_, ns_ = plant(250, 1.5, 1.0, .7, 1.2), plant(170, .9, .6, .16, .36)

# ---- Daylight and a camera that matches the photo
w = bpy.data.worlds.new("Forest Daylight"); w.use_nodes = True
bg = next(x for x in w.node_tree.nodes if x.type == 'BACKGROUND'); bg.inputs[0].default_value = (.86,.93,1,1); bg.inputs[1].default_value = 1.8
scene.world = w
l = bpy.data.lights.new("Soft Sun", 'SUN'); l.energy = 2.2; l.angle = radians(25); l.color = (1,.93,.82)
o = put("Soft Sun", l); o.rotation_euler = (V((-.45,.35,-1))).to_track_quat('-Z','Y').to_euler()
cd = bpy.data.cameras.new("Photo Camera"); cd.sensor_fit = 'HORIZONTAL'; cd.lens = 80; cam = put("Photo Camera", cd)
cam.location = (8.0,-4.3,1.15); cam.rotation_euler = (V((0,.1,.80))-cam.location).to_track_quat('-Z','Y').to_euler(); scene.camera = cam
rd = scene.render; rd.resolution_x, rd.resolution_y = 1080, 1920
bpy.ops.ed.undo_push(message="Forest road")
result = {"build_secs": round(time.time()-T0,1), "trees": nt_, "saplings": ns_}
