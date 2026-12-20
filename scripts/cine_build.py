"""Background Blender: turn the saved scene copy into a four-shot driving film.
usage: blender -b lambo_scene.blend -P cine_build.py -- out.blend"""
import bpy, sys, random, time
import numpy as np
from math import sin, cos, pi, radians, sqrt, atan, exp
from mathutils import Vector, noise, Euler, Matrix
V = Vector; random.seed(11); T0 = time.time()
OUT = sys.argv[sys.argv.index("--") + 1]
scene = bpy.context.scene
bpy.context.preferences.edit.keyframe_new_interpolation_type = 'LINEAR'   # this process only, never saved
FPS, SPEED, X0, LAST = 24, 20.0, 10.0, 312
HW, LANE = 3.8, -0.9

# ---- Clear the old short road, keep its materials and tree shapes
trunks = [bpy.data.meshes[f"Tree Trunk {i}"] for i in range(1, 7)]
crowns = [bpy.data.meshes[f"Tree Leaves {i}"] for i in range(1, 7)]
for m in trunks + crowns: m.use_fake_user = True
old = bpy.data.collections["Forest Road"]
for o in list(old.all_objects): bpy.data.objects.remove(o)
for c in list(old.children): bpy.data.collections.remove(c)
bpy.data.collections.remove(old)
for n in ("Car", "Supercar", "Stage", "Studio HD"):      # unused in the film
    c = bpy.data.collections.get(n)
    if c:
        for o in list(c.objects): bpy.data.objects.remove(o)
        bpy.data.collections.remove(c)
def newcol(n):
    c = bpy.data.collections.new(n); scene.collection.children.link(c); return c
env, tcol, lcol, ccol = newcol("Road"), newcol("Forest"), newcol("Moving Leaves"), newcol("Cameras")
asph, soil, fallen = (bpy.data.materials[n] for n in ("Forest Asphalt", "Forest Floor", "Fallen Leaves"))
def put(n, d, c):
    o = bpy.data.objects.new(n, d); c.objects.link(o); return o

# ---- Road path
def rc(x): return 5*sin(x/38)
def sl(x): return 5/38*cos(x/38)
def head(x): return atan(sl(x))
def P(x, u, z=0):
    h = head(x); return V((x - sin(h)*u, rc(x) + cos(h)*u, z))
def off(x, y): return (y - rc(x))*cos(head(x))
def gz(x, u):
    e = abs(u) - HW
    if e < 0: return -.05
    k = min(e/5, 1); p = P(x, u)
    return -.02 + k*(.15 + .40*noise.noise(V((p.x*.13, p.y*.13, 0))) + .08*noise.noise(V((p.x*.8, p.y*.8, 5))))
XA, XB = -70, 340
def strip(n, us, step, zf, m):
    xs = [XA + step*i for i in range(int((XB-XA)/step)+1)]; W = len(us)
    v = [P(x, u, zf(x, u)) for x in xs for u in us]
    f = [(i*W+j, (i+1)*W+j, (i+1)*W+j+1, i*W+j+1) for i in range(len(xs)-1) for j in range(W-1)]
    me = bpy.data.meshes.new(n); me.from_pydata(v, [], f); me.update(); me.shade_smooth(); me.materials.append(m); return put(n, me, env)
strip("Road", [-HW + 2*HW*j/16 for j in range(17)], .5, lambda x, u: -.03 if abs(u) > HW-.01 else 0, asph)
half = [HW-.25 + (70-HW)*(j/46)**1.7 for j in range(47)]
strip("Forest Ground", [-u for u in half[::-1]] + half, 1.0, gz, soil)

# ---- Fallen leaves
autumn = [(.26,.10,.035),(.19,.07,.026),(.31,.14,.05),(.13,.05,.022),(.34,.17,.065),(.24,.085,.03),(.22,.10,.045),(.36,.20,.06)]
ROWS = [(-.5,.02),(-.2,.24),(.2,.22),(.5,.01)]
TV = np.array([[x, w*s, abs(s)*.10 + .22*x*x] for x, w in ROWS for s in (-1,0,1)])
TF = np.array([[r*3+c, r*3+3+c, r*3+4+c, r*3+1+c] for r in range(3) for c in range(2)])
def leafmesh(n, Ps, Rs, Ss, Cs):
    k, t = len(Ps), len(TV)
    vv = (np.einsum('kij,tj->kti', Rs, TV)*Ss[:,None,None] + Ps[:,None,:]).reshape(-1,3)
    ff = (TF[None] + (np.arange(k)*t)[:,None,None]).reshape(-1,4)
    me = bpy.data.meshes.new(n); me.vertices.add(len(vv)); me.vertices.foreach_set("co", vv.ravel().astype(np.float32))
    me.loops.add(ff.size); me.loops.foreach_set("vertex_index", ff.ravel().astype(np.int32))
    me.polygons.add(len(ff)); me.polygons.foreach_set("loop_start", (np.arange(len(ff))*4).astype(np.int32)); me.update(calc_edges=True)
    a = me.color_attributes.new("LeafCol", 'FLOAT_COLOR', 'POINT')
    a.data.foreach_set("color", np.repeat(np.c_[Cs, np.ones(k)], t, 0).ravel().astype(np.float32))
    me.materials.append(fallen); me.validate(); return me
def colour():
    c = random.choice(autumn); g = random.uniform(.75, 1.25); return [min(1, q*g) for q in c]
Ps, Rs, Ss, Cs = [], [], [], []
while len(Ps) < 430000:
    x = random.uniform(-15, 315)
    u = random.uniform(-HW, HW) if random.random() < .72 else random.choice((-1,1))*(HW + abs(random.gauss(0, 3.2)))
    if abs(u) < HW:
        d = .38 + .8*noise.noise(V((x*.3, u*.9, 1))) + .55*noise.noise(V((x*1.2, u*1.8, 9))) + .6*max(0, abs(u)-HW+1.5)/1.5
        if min(abs(u-LANE-.85), abs(u-LANE+.85)) < .28: d *= .35       # swept by tyres
        if random.random() > d: continue
        z = .012 + random.random()*.02
    else: z = max(gz(x, u), -.02) + .02 + random.random()*.03
    Ps.append(P(x, u, z)); Ss.append(random.uniform(.035, .085)); Cs.append(colour())
    Rs.append(np.array(Euler((random.gauss(0,.28), random.gauss(0,.28), random.uniform(0,2*pi))).to_matrix()))
put("Fallen Leaves", leafmesh("Fallen Leaves Long", np.array(Ps), np.array(Rs), np.array(Ss), np.array(Cs)), env)

# ---- Forest along the whole road
cells = {}; n_tr = 0
def plant(count, gap, emin, emax, smin, smax, power):
    global n_tr
    made = tries = 0
    while made < count and tries < count*30:
        tries += 1; x = random.uniform(XA+2, XB-2); u = random.choice((-1,1))*(HW + emin + (emax-emin)*random.random()**power)
        p = P(x, u, gz(x, u)-.08)
        if (p-P(57, -5.0)).length < 4: continue
        key = (int(p.x//3), int(p.y//3))
        if any((p.x-q.x)**2+(p.y-q.y)**2 < gap*gap for i in (-1,0,1) for j in (-1,0,1) for q in cells.get((key[0]+i, key[1]+j), ())): continue
        cells.setdefault(key, []).append(p); made += 1; n_tr += 1; k = random.randrange(6); s = random.uniform(smin, smax)
        a = put("Tree", trunks[k], tcol); a.location = p; a.scale = (s,)*3; a.rotation_euler = (0,0,random.uniform(0,2*pi))
        b = put("Tree Crown", crowns[k], tcol); b.parent = a
plant(1900, 1.6, 1.3, 46, .75, 1.2, 1.15); plant(900, .9, .8, 30, .14, .34, 1.0)

# ---- Tuck the front wheels in: deepen the arches, then move the wheels
import bmesh
from mathutils.bvhtree import BVHTree
body = bpy.data.objects["HD Body"]; cut = []
def top(x, y):
    t = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get()); h = t.ray_cast(V((x, y, 3)), V((0,0,-1))); return h[0].z if h[0] else None
probe = [(1.33+dx, s_*y) for dx in (-.35,-.25,-.1,0,.1,.2,.3,.36) for y in (.76,.80,.84) for s_ in (-1,1)]
before = [top(*q) for q in probe]
for s_ in (-1, 1):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=128, radius1=.3845, radius2=.3845, depth=.5)
    bmesh.ops.rotate(bm, matrix=Matrix.Rotation(pi/2, 3, 'X'), verts=bm.verts)
    me = bpy.data.meshes.new("cut"); bm.to_mesh(me); bm.free(); me.materials.append(bpy.data.materials["HD Satin Black"])
    c = put("cut", me, env); c.location = (1.33, s_*(.745+.25), .34); cut.append(c)
    m = body.modifiers.new("Arch", 'BOOLEAN'); m.operation = 'DIFFERENCE'; m.object = c; m.solver = 'EXACT'; m.material_mode = 'TRANSFER'
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
me = bpy.data.meshes.new_from_object(body.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
body.modifiers.clear(); body.data = me
for c in cut: bpy.data.objects.remove(c)
bpy.context.view_layer.update(); after = [top(*q) for q in probe]
print("HOOD CHANGE", max(abs((a or 0)-(b or 0)) for a, b in zip(before, after)))
for n, s_ in (("FL", 1), ("FR", -1)): bpy.data.objects["HD Wheel "+n].location.y = s_*.79

# ---- Car animation
root = bpy.data.objects["Supercar HD"]
wheels = [o for o in root.children if o.name.startswith("HD Wheel")]
chassis = put("Chassis", None, root.users_collection[0]); chassis.parent = root
for o in list(root.children):
    if o is not chassis and o not in wheels: o.parent = chassis
def carx(f): return X0 + SPEED*(f-1)/FPS
dist = 0; prev = None
for f in range(-4, LAST+6):
    x = carx(f); p = P(x, LANE); dist += (p-prev).length if prev else 0; prev = p; t = f/FPS
    root.location = p; root.rotation_euler = (0, 0, head(x))
    root.keyframe_insert("location", frame=f); root.keyframe_insert("rotation_euler", frame=f)
    curv = -5/38**2*sin(x/38)
    chassis.location = (0, 0, .004*noise.noise(V((t*5, 0, 0))) + .003*noise.noise(V((t*14, 3, 0))))
    chassis.rotation_euler = (radians(250*curv + .25*noise.noise(V((t*3, 7, 0)))), radians(.22*noise.noise(V((t*2.5, 0, 9)))), 0)
    chassis.keyframe_insert("location", frame=f); chassis.keyframe_insert("rotation_euler", frame=f)
    for w in wheels:
        r = w.location.z
        w.rotation_euler = (0, dist/r, atan(2.65*curv) if w.location.x > 0 else 0); w.keyframe_insert("rotation_euler", frame=f)

# ---- Leaves blown up by the car, and leaves drifting down
singles = [leafmesh(f"Leaf {i}", np.zeros((1,3)), np.eye(3)[None], np.ones(1), np.array([colour()])) for i in range(16)]
for i in range(2600):
    f0 = random.uniform(-20, LAST); x = carx(f0) - random.uniform(.8, 2.4); side = random.choice((-1,1)); uu = LANE + side*random.uniform(.2, 1.25)
    o = put("Blown Leaf", random.choice(singles), lcol); o.scale = (random.uniform(.045, .095),)*3
    p = P(x, uu, .03); h = head(x); fw, lat = V((cos(h), sin(h), 0)), V((-sin(h), cos(h), 0))
    v = fw*SPEED*random.uniform(.10, .42) + lat*side*random.uniform(-.6, 2.4) + V((0,0,random.uniform(1.0, 5.2)))
    rot = V([random.uniform(0, 6) for _ in range(3)]); spin = V([random.gauss(0, 9) for _ in range(3)]); ph = random.uniform(0, 6)
    f = int(f0); o.location = p; o.rotation_euler = rot; o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)
    for k in range(1, 73):
        dt = 1/FPS; drag = exp(-dt/.45); v.x *= drag; v.y *= drag; v.z = v.z*drag - 1.15*(1-drag)*1.4
        p = p + v*dt + lat*(.012*sin(k*.35+ph)); g = .03
        rot = rot + spin*dt; spin *= .985
        if p.z < g: p.z = g; v *= .5; spin *= .4
        if k % 2 == 0 or k < 12:
            o.location = p; o.rotation_euler = rot; o.keyframe_insert("location", frame=f+k); o.keyframe_insert("rotation_euler", frame=f+k)
for i in range(420):
    x = random.uniform(0, 300); u = random.uniform(-7, 7); z = random.uniform(1, 11); f0 = random.randrange(0, 60)
    o = put("Falling Leaf", random.choice(singles), lcol); o.scale = (random.uniform(.04, .075),)*3; ph = random.uniform(0, 6); sp = [random.uniform(-3, 3) for _ in range(3)]
    for f in range(0, LAST+7, 6):
        t = f/FPS; zz = (z - .75*t) % 11; o.location = P(x + .35*sin(t*1.7+ph), u + .4*cos(t*1.3+ph), zz+.03); o.rotation_euler = [ph + s*t for s in sp]
        o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_euler", frame=f)

# ---- Cameras: one per shot, switched by timeline markers
def ease(t): t = min(max(t, 0), 1); return t*t*(3-2*t)
def mix(a, b, t): return a + (b-a)*t
def rel(f, ahead, side, z):       # a point relative to the car, following the road
    return P(carx(f)+ahead, LANE+side, z)
def shot(n, f0, f1, lens, fstop, pos, tgt, shake):
    c = bpy.data.cameras.new(n); c.lens = lens; c.clip_start = .05; c.clip_end = 600; o = put(n, c, ccol); o.rotation_mode = 'QUATERNION'
    c.dof.use_dof = True; c.dof.aperture_fstop = fstop; q0 = None
    for f in range(f0-2, f1+3):
        t = (f-f0)/(f1-f0); s = f/FPS
        p = pos(f, t) + shake*V([noise.noise(V((s*2.2, i*7.1, f0))) for i in range(3)])
        g = tgt(f, t) + shake*1.4*V([noise.noise(V((s*1.8, i*5.3, f0+50))) for i in range(3)])
        q = (g-p).to_track_quat('-Z', 'Y')
        if q0 and q0.dot(q) < 0: q.negate()
        q0 = q; o.location = p; o.rotation_quaternion = q; c.dof.focus_distance = max(.5, (rel(f, 1.2, 0, .6)-p).length - .6)
        o.keyframe_insert("location", frame=f); o.keyframe_insert("rotation_quaternion", frame=f); c.dof.keyframe_insert("focus_distance", frame=f)
    scene.timeline_markers.new(n, frame=f0).camera = o; return o
def s1_tgt(f, t): return rel(f, .6, 0, .55)
cams = [
 shot("Shot 1 Fly-by", 1, 72, 35, 4.0, lambda f, t: P(57, -5.0, .5), s1_tgt, .015),
 shot("Shot 2 Side", 73, 144, 26, 3.5, lambda f, t: rel(f, mix(-2.6, 1.9, ease(t)), 3.5, mix(.45, .75, t)), lambda f, t: rel(f, mix(-.5, .75, ease(t)), 0, .52), .03),
 shot("Shot 3 Front", 145, 228, 50, 2.8, lambda f, t: rel(f, mix(7.6, 6.6, t), mix(3.1, -1.6, ease(t)), mix(.55, 1.0, t)), lambda f, t: rel(f, .5, 0, .52), .03),
 shot("Shot 4 Rise", 229, 312, 32, 4.0, lambda f, t: rel(f, mix(-5.2, -17, ease(t*.95)), mix(-1.6, 1.1, ease(t)), mix(.55, 4.6, ease(t))), lambda f, t: rel(f, mix(0, 5, t), 0, mix(.6, .9, t)), .025)]
scene.camera = cams[0]

# ---- Low warm sun, cool sky
bg = next(n for n in scene.world.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (.92,.92,.90,1); bg.inputs[1].default_value = 1.15
l = bpy.data.lights.new("Low Sun", 'SUN'); l.energy = 13; l.angle = radians(1.2); l.color = (1,.80,.55)
put("Low Sun", l, env).rotation_euler = V((-.50, .42, -.72)).to_track_quat('-Z','Y').to_euler()

# ---- Haze that thickens with distance, seen by the camera only
for n in ("Forest Asphalt", "Forest Floor", "Forest Bark", "Fallen Leaves", "Tree Leaves"):
    nt = bpy.data.materials[n].node_tree; L = nt.links.new
    out = next(q for q in nt.nodes if q.type == 'OUTPUT_MATERIAL'); src = out.inputs['Surface'].links[0].from_socket
    cd = nt.nodes.new('ShaderNodeCameraData'); lp = nt.nodes.new('ShaderNodeLightPath'); em = nt.nodes.new('ShaderNodeEmission'); mx = nt.nodes.new('ShaderNodeMixShader')
    em.inputs['Color'].default_value = (.95,.84,.66,1); em.inputs['Strength'].default_value = .55
    def M(op, a, b=None):
        q = nt.nodes.new('ShaderNodeMath'); q.operation = op
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): q.inputs[i].default_value = v
            else: L(v, q.inputs[i])
        return q.outputs[0]
    fog = M('SUBTRACT', 1.0, M('EXPONENT', M('MULTIPLY', cd.outputs['View Distance'], -.0038)))
    L(M('MULTIPLY', fog, lp.outputs['Is Camera Ray']), mx.inputs[0]); L(src, mx.inputs[1]); L(em.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs['Surface'])
scene.view_settings.exposure = -.1

# ---- Render settings
r = scene.render; r.engine = 'CYCLES'; r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 804, 100
r.fps = FPS; r.use_motion_blur = True; r.motion_blur_shutter = .5; r.use_persistent_data = True
scene.frame_start, scene.frame_end = 1, LAST; scene.frame_set(1)
cy = scene.cycles; cy.samples = 72; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .03; cy.use_denoising = True
cy.max_bounces = 8; cy.transparent_max_bounces = 8; cy.sample_clamp_indirect = 6
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("BUILT", n_tr, "trees in", round(time.time()-T0), "s")
