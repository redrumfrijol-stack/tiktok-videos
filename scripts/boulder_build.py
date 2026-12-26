
import bpy, bmesh, math, random, wave, os, numpy as np
from mathutils import Vector, Matrix, noise
K = {}; exec(compile(bpy.data.texts['gamekit.py'].as_string(), 'gamekit', 'exec'), K)
B = {}; exec(compile(bpy.data.texts['color_war.py'].as_string(), 'cw', 'exec'), B)
SM = {}; exec(compile(bpy.data.texts['boulder_sim.py'].as_string(), 'bsim', 'exec'), SM)
SB = {}; exec(compile(bpy.data.texts['sea_build.py'].as_string(), 'seab', 'exec'), SB)
link, keys, af, show = K['link'], K['curve_keys'], K['action_for'], K['show']
cube_mesh, flat = B['cube_mesh'], B['flat']
FPS = 30; RB = 1.0; BR = 1.5; R = 10.0; G = 16.0
LENS = 42.0
COLS = [(.93,.24,.28),(.2,.52,.96),(.24,.8,.4),(1,.8,.12),(.6,.3,.92),(1,.45,.05),(1,.45,.78),(.86,.88,.93)]
NAMES = ['RED','BLUE','GREEN','GOLD','PURPLE','ORANGE','PINK','WHITE']
LIB = ['RED BALL','BLUE CUBE','GREEN PYRAMID','GOLD DIAMOND','PURPLE GEM','ORANGE DICE','PINK DONUT','WHITE BALL']
PARAMS = dict(pd0=.7, gap0=2.4, gmin=1.3, gdec=.03)
def lin(c): return tuple(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in c)
def sm(u): u = min(1, max(0, u)); return u*u*(3-2*u)

# ---------- materials ----------
def newmat(name):
    m = bpy.data.materials.get(name)
    if m: bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name); m.use_nodes = True; return m
def pbr(name, rgb, rough=.4, coat=0.0, emit=0.0, alpha=1.0, spec=.5):
    m = newmat(name); b = m.node_tree.nodes['Principled BSDF']; l = lin(rgb)
    b.inputs['Base Color'].default_value = (*l, 1); b.inputs['Roughness'].default_value = rough
    for k_, v in (('Coat Weight', coat), ('Coat Roughness', .05), ('Specular IOR Level', spec)):
        try: b.inputs[k_].default_value = v
        except Exception: pass
    if emit:
        b.inputs['Emission Color'].default_value = (*l, 1); b.inputs['Emission Strength'].default_value = emit
    if alpha < 1:
        b.inputs['Alpha'].default_value = alpha
        try: m.surface_render_method = 'BLENDED'
        except Exception: m.blend_method = 'BLEND'
    return m
def grass_mat():
    m = newmat('BD_grass'); nt = m.node_tree; b = nt.nodes['Principled BSDF']; L = nt.links.new
    tc = nt.nodes.new('ShaderNodeTexCoord'); n1 = nt.nodes.new('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = .5; n1.inputs['Detail'].default_value = 5
    n2 = nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 55; n2.inputs['Detail'].default_value = 4
    n3 = nt.nodes.new('ShaderNodeTexNoise'); n3.inputs['Scale'].default_value = 7; n3.inputs['Detail'].default_value = 3
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position = .35; cr.color_ramp.elements[0].color = (.05, .22, .03, 1); cr.color_ramp.elements[1].position = .65; cr.color_ramp.elements[1].color = (.20, .50, .07, 1)
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs[7].default_value = (.035, .15, .02, 1)
    mu = nt.nodes.new('ShaderNodeMath'); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = .55
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .6; bp.inputs['Distance'].default_value = .06
    L(tc.outputs['Object'], n1.inputs['Vector']); L(tc.outputs['Object'], n2.inputs['Vector']); L(tc.outputs['Object'], n3.inputs['Vector'])
    L(n1.outputs['Fac'], cr.inputs['Fac']); L(n2.outputs['Fac'], mu.inputs[0]); L(mu.outputs[0], mx.inputs['Factor']); L(cr.outputs['Color'], mx.inputs[6]); L(mx.outputs[2], b.inputs['Base Color'])
    L(n2.outputs['Fac'], bp.inputs['Height']); L(bp.outputs['Normal'], b.inputs['Normal']); b.inputs['Roughness'].default_value = .78
    return m
def rock_mat(name, sc_=1.0):
    m = newmat(name); nt = m.node_tree; b = nt.nodes['Principled BSDF']; L = nt.links.new
    tc = nt.nodes.new('ShaderNodeTexCoord'); vo = nt.nodes.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 2.4*sc_
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3.2*sc_; nz.inputs['Detail'].default_value = 8
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].position = .3; cr.color_ramp.elements[0].color = (.05, .04, .032, 1); cr.color_ramp.elements[1].position = .7; cr.color_ramp.elements[1].color = (.30, .25, .19, 1)
    cr2 = nt.nodes.new('ShaderNodeValToRGB'); cr2.color_ramp.elements[0].position = 0.0; cr2.color_ramp.elements[0].color = (.18, .17, .16, 1); cr2.color_ramp.elements[1].position = .22; cr2.color_ramp.elements[1].color = (1, 1, 1, 1)
    mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1.0
    ad = nt.nodes.new('ShaderNodeMath'); ad.operation = 'ADD'
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 1.3; bp.inputs['Distance'].default_value = .18
    L(tc.outputs['Object'], vo.inputs['Vector']); L(tc.outputs['Object'], nz.inputs['Vector']); L(nz.outputs['Fac'], cr.inputs['Fac']); L(vo.outputs['Distance'], cr2.inputs['Fac'])
    L(cr.outputs['Color'], mx.inputs[6]); L(cr2.outputs['Color'], mx.inputs[7]); L(mx.outputs[2], b.inputs['Base Color'])
    L(nz.outputs['Fac'], ad.inputs[0]); L(vo.outputs['Distance'], ad.inputs[1]); L(ad.outputs[0], bp.inputs['Height']); L(bp.outputs['Normal'], b.inputs['Normal']); b.inputs['Roughness'].default_value = .93
    return m
def glassy(name, rgb, alpha, emit):
    m = pbr(name, rgb, .6, 0, 0, alpha); b = m.node_tree.nodes['Principled BSDF']; l = lin(rgb)
    b.inputs['Emission Color'].default_value = (*l, 1); b.inputs['Emission Strength'].default_value = emit; return m

# ---------- geometry ----------
def island(sc, name, Rr, depth, seed, mgrass, mrock, res=80):
    off = Vector((seed*7.3, seed*3.1, seed*1.7)); bm = bmesh.new(); rings = []
    nt_ = 20
    for k in range(nt_+1): rings.append((Rr*.965*k/nt_, 0, 0))
    rings.append((Rr*.99, -.06*Rr/10, 0)); rings.append((Rr*1.0, -.35*Rr/10, 1))
    for fr, fd in ((.99, .10), (.93, .22), (.80, .38), (.62, .56), (.42, .74), (.22, .88), (.08, .97), (0, 1.0)):
        rings.append((Rr*fr, -depth*fd, 1))
    idx = []; mats = []
    for j, (r, z, mi) in enumerate(rings):
        row = []
        if r == 0:
            v = bm.verts.new((0, 0, z + (noise.fractal(off, 1, 2, 3)*.03 if j == 0 else 0))); row = [v]*res
        else:
            for i in range(res):
                a = 2*math.pi*i/res; x, y = r*math.cos(a), r*math.sin(a)
                if mi == 0 and j <= nt_: zz = z + noise.fractal(Vector((x, y, 0))*.9+off, 1, 2, 3)*.05
                else:
                    p = Vector((x, y, z))*.32+off; n = noise.fractal(p, 1, 2.1, 5); n2 = noise.cell(p*2.2)
                    sc_ = 1.0 if j < nt_+2 else 1.0
                    rr = r*(1+.12*n*(j-nt_)/8.0); x, y = rr*math.cos(a), rr*math.sin(a); zz = z + (n*.9+n2*.4)*(.2*Rr/10)*(1+(j-nt_))
                row.append(bm.verts.new((x, y, zz)))
        idx.append(row)
    bm.verts.ensure_lookup_table()
    for j in range(len(rings)-1):
        for i in range(res):
            a, b_, c, d = idx[j][i], idx[j][(i+1) % res], idx[j+1][(i+1) % res], idx[j+1][i]
            vs = []
            for v in (a, b_, c, d):
                if v not in vs: vs.append(v)
            if len(vs) >= 3:
                try:
                    f = bm.faces.new(vs); f.material_index = rings[j+1][2]; f.smooth = True
                except ValueError: pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name+'_m'); bm.to_mesh(me); bm.free()
    me.materials.append(mgrass); me.materials.append(mrock)
    for p in me.polygons: p.use_smooth = True
    return link(sc, bpy.data.objects.new(name, me))
def boulder_mesh():
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=BR)
    for v in bm.verts:
        p = v.co.copy(); n = noise.fractal(p*.9+Vector((11, 7, 3)), 1.0, 2.1, 5)*.30 + noise.cell(p*1.6)*.10 - .05
        v.co = p*(1+n/BR)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('BD_boulder_m'); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = True
    return me
def tuft_mesh(mat_):
    bm = bmesh.new()
    for k in range(4):
        a = k*1.57+.4; bmesh.ops.create_cone(bm, cap_ends=False, segments=4, radius1=.05, radius2=0.0, depth=.42+.1*(k % 2), matrix=Matrix.Translation((.07*math.cos(a), .07*math.sin(a), .2))@Matrix.Rotation(.25, 4, (math.sin(a), -math.cos(a), 0)))
    me = bpy.data.meshes.new('BD_tuft_m'); bm.to_mesh(me); bm.free(); me.materials.append(mat_); return me
def cloud_clump(sc, name, x, y, z, s, mat_, rg, mesh):
    root = bpy.data.objects.new(name, None); link(sc, root); root.location = (x, y, z)
    for k in range(rg.randint(4, 7)):
        o = bpy.data.objects.new(name+'_p', mesh); link(sc, o, root); o.location = (rg.uniform(-1.4, 1.4)*s, rg.uniform(-1.0, 1.0)*s, rg.uniform(-.2, .5)*s)
        q = rg.uniform(.6, 1.2)*s; o.scale = (q*1.2, q, q*.7)
    return root

def build(seed=5):
    sim = SM['simulate'](seed, **PARAMS); assert sim, 'no win'
    hist = sim['hist']; END = sim['last']; win, wf = sim['win']; N = 8
    ex = {}
    for f, i in sim['exits']: ex[i] = f
    hitset = {(f, i) for f, i, x, y, b in sim['hits']}
    name = 'BoulderDodge'
    old = bpy.data.scenes.get(name)
    if old:
        for o in list(old.collection.all_objects): bpy.data.objects.remove(o)
        bpy.data.scenes.remove(old)
    sc = bpy.data.scenes.new(name); src = bpy.data.scenes['BarJump2']
    r = sc.render; r.engine = src.render.engine; r.resolution_x, r.resolution_y, r.fps = 1080, 1920, 30
    sc.frame_start, sc.frame_end = 1, END; sc.view_settings.view_transform = 'Standard'; sc.view_settings.exposure = -.35
    try: sc.eevee.taa_render_samples = 32
    except Exception: pass
    for a_, v_ in (('use_raytracing', True), ('use_gtao', True), ('use_shadows', True)):
        try: setattr(sc.eevee, a_, v_)
        except Exception: pass
    SB['setup_world'](sc)
    sun = bpy.data.objects.new('BD_Sun', bpy.data.lights.new('BD_Sun', 'SUN')); link(sc, sun); sun.data.energy = 4.0; sun.data.angle = .03; sun.data.color = (1, .95, .86)
    sun.rotation_euler = (math.radians(48), math.radians(8), math.radians(-35))
    fill = bpy.data.objects.new('BD_Fill', bpy.data.lights.new('BD_Fill', 'SUN')); link(sc, fill); fill.data.energy = .8; fill.data.color = (.7, .85, 1); fill.rotation_euler = (math.radians(70), 0, math.radians(140))
    cd = bpy.data.cameras.new('BD_Cam'); cam = link(sc, bpy.data.objects.new('BD_Cam', cd)); cam.location = (5.1, -25.6, 18.5); cam.rotation_euler = (.977, 0, .197)
    cd.sensor_fit = 'HORIZONTAL'; cd.sensor_width = 36; cd.lens = LENS; cd.clip_end = 600; sc.camera = cam
    # ----- scenery -----
    mg = grass_mat(); mrk = rock_mat('BD_rock', 1.0); mrk2 = rock_mat('BD_rock_far', .5)
    pf = island(sc, 'BD_Platform', R, 16.0, 3, mg, mrk)
    rg = random.Random(3)
    tm = tuft_mesh(pbr('BD_tuft', (.12, .42, .08), .8))
    for k in range(260):
        a = rg.uniform(0, 6.283); d = R*.95*math.sqrt(rg.random()); o = link(sc, bpy.data.objects.new('BD_tuft', tm)); o.location = (d*math.cos(a), d*math.sin(a), 0); o.rotation_euler = (0, 0, rg.uniform(0, 6.28)); s_ = rg.uniform(.6, 1.2); o.scale = (s_, s_, s_)
    pm_ = pbr('BD_pebble', (.45, .42, .38), .9)
    for k in range(70):
        ob = K['sphere'](sc, 'BD_peb', 1.0, pm_, None, 8, 6); a = rg.uniform(0, 6.283); d = R*.96*math.sqrt(rg.random()); s_ = rg.uniform(.06, .17); ob.location = (d*math.cos(a), d*math.sin(a), s_*.3); ob.scale = (s_*rg.uniform(1, 1.6), s_*rg.uniform(1, 1.6), s_*.6)
    fm = [pbr('BD_fl%d' % k, c, .5, 0, .3) for k, c in enumerate([(1, .9, .2), (1, 1, 1), (1, .5, .7), (.6, .6, 1)])]
    for k in range(80):
        ob = K['sphere'](sc, 'BD_flower', .06, fm[k % 4], None, 8, 5); a = rg.uniform(0, 6.283); d = R*.93*math.sqrt(rg.random()); ob.location = (d*math.cos(a), d*math.sin(a), .34)
    # far floating islands with trees
    trunk = pbr('BD_trunk', (.25, .15, .08), .9); leaf = [pbr('BD_leaf%d' % k, c, .8) for k, c in enumerate([(.1, .38, .08), (.14, .45, .1), (.08, .30, .06)])]
    cl = pbr('BD_cloud', (.97, .98, 1.0), 1.0, 0, .08)
    cmesh = bpy.data.meshes.new('BD_cloud_m'); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0); bm.to_mesh(cmesh); bm.free(); cmesh.materials.append(cl)
    for p in cmesh.polygons: p.use_smooth = True
    ISL = [(-24, 26, -3, 6, 9), (26, 34, 2, 8, 11), (-6, 52, 7, 10, 13), (38, 8, -9, 5, 8), (-38, 8, -13, 7, 9), (8, 80, 12, 15, 18), (-30, 62, 14, 7, 9), (46, 52, -6, 9, 11), (-52, 40, 2, 8, 10), (20, 20, -24, 4, 6)]
    for k, (x, y, z, rr, dp) in enumerate(ISL):
        o = island(sc, 'BD_FarIsle%d' % k, rr, dp, 10+k, mg, mrk2, 56); o.location = (x, y, z); o.rotation_euler[2] = rg.uniform(0, 6.28)
        for t in range(max(2, int(rr*.7))):
            a = rg.uniform(0, 6.283); d = rr*.7*math.sqrt(rg.random()); tx, ty = x+d*math.cos(a), y+d*math.sin(a); h = rg.uniform(1.6, 2.6)*rr/6
            tr = K['sphere'](sc, 'BD_tr', 1, trunk, None, 6, 4); tr.location = (tx, ty, z+h*.5); tr.scale = (.22*rr/6, .22*rr/6, h*.5)
            for q in range(3):
                lv = K['sphere'](sc, 'BD_lv', 1, leaf[(t+q) % 3], None, 10, 6); s_ = (1.5-.25*q)*rr/6*rg.uniform(.9, 1.2); lv.location = (tx+rg.uniform(-.3, .3), ty+rg.uniform(-.3, .3), z+h+q*.9*rr/6); lv.scale = (s_, s_, s_*.85)
    for k in range(44): cloud_clump(sc, 'BD_cl', rg.uniform(-90, 90), rg.uniform(-30, 110), rg.uniform(-38, -24), rg.uniform(5, 10), cl, rg, cmesh)
    for k in range(16): cloud_clump(sc, 'BD_clh', rg.choice([-1, 1])*rg.uniform(50, 110), rg.uniform(40, 130), rg.uniform(-10, 22), rg.uniform(5, 9), cl, rg, cmesh)
    # ----- boulders -----
    bmesh_ = boulder_mesh(); bmesh_.materials.append(rock_mat('BD_boulder_rock', .9))
    dust = glassy('BD_dust', (.72, .62, .5), .42, .08); spark = pbr('BD_spark', (1, .9, .4), .4, 0, 3.0)
    warn = glassy('BD_warn', (1, .22, .08), .5, 3.2)
    def pos_of(b, s): return (b['px']*b['d']+b['dx']*s, b['py']*b['d']+b['dy']*s)
    dustproto = K['sphere'](sc, 'BD_dustproto', 1.0, dust, None, 10, 6); dmesh = dustproto.data; bpy.data.objects.remove(dustproto)
    spmesh = K['sphere'](sc, 'BD_spproto', 1.0, spark, None, 8, 5); spm = spmesh.data; bpy.data.objects.remove(spmesh)
    def puff(x, y, z, f, size, life=16, rise=.5, mesh=None, jit=False):
        o = bpy.data.objects.new('BD_puff', mesh or dmesh); link(sc, o); o.location = (x, y, z)
        fs = [f-1, f, f+life*.35, f+life];
        for a_ in range(3): keys(af(o), 'scale', a_, [1, f, f+int(life*.35), f+life], [0, size*.5, size, 0])
        keys(af(o), 'location', 2, [1, f, f+life], [z, z, z+rise]);
        return o
    bsp = random.Random(9)
    bshow = []
    sound_ev = []   # (frame, kind, vol)
    for b in sim['boulders']:
        chord = math.sqrt(max(0.0, R*R-b['d']*b['d'])); t0 = b['t0']; vb = sim['vb']
        def tfor(s): return t0+(s+R+4)/vb
        tin = tfor(-chord); tout = tfor(chord)
        fs = int(round((tin-.7)*FPS)); fe = int(round((tout+1.9)*FPS))
        fland = int(round(tin*FPS)); fexit = int(round(tout*FPS))
        crum = [c for c in sim['crumbles'] if c[1] == b['id']]
        fc = crum[0][0] if crum else None
        if fc is not None and fc < fe: fe = fc+8
        fs = max(1, fs); fe = min(END, fe)
        if fs >= END: continue
        o = bpy.data.objects.new('BD_Boulder', bmesh_); link(sc, o); vs = 1.0+.12*math.sin(b['id']*2.3); frs = list(range(fs, fe+1))
        X = []; Y = []; Zs = []; Q = []; S_ = []; prevq = None
        for f in frs:
            t = f/FPS; s = -(R+4)+vb*(t-t0); x, y = pos_of(b, s)
            if s < -chord: tb = (-chord-s)/vb; z = BR+.5*G*tb*tb
            elif s <= chord: z = BR+.05*abs(math.sin(s*2.2))
            else: ta = (s-chord)/vb; z = BR-.5*G*ta*ta
            ang = s/BR*1.0+b['id']; q = Matrix.Rotation(ang, 3, (b['px'], b['py'], 0.0)).to_quaternion()
            if prevq is not None and q.dot(prevq) < 0: q.negate()
            prevq = q; sc_ = vs
            if fc is not None and f >= fc: sc_ = vs*max(0.0, 1-(f-fc)/8.0)
            X.append(x); Y.append(y); Zs.append(z); Q.append(q); S_.append(sc_)
        bag = af(o); fr_ = np.array(frs, dtype=np.float32)
        keys(bag, 'location', 0, fr_, X); keys(bag, 'location', 1, fr_, Y); keys(bag, 'location', 2, fr_, Zs)
        o.rotation_mode = 'QUATERNION'
        for a_ in range(4): keys(bag, 'rotation_quaternion', a_, fr_, [q[a_] for q in Q])
        for a_ in range(3): keys(bag, 'scale', a_, fr_, S_)
        show([o], [(fs, fe)], END)
        # warning strip
        wl = chord*2; wo = bpy.data.objects.new('BD_warnstrip', None)
        me = bpy.data.meshes.new('BD_warn_m'); me.from_pydata([(-wl/2, -BR*1.05, 0), (wl/2, -BR*1.05, 0), (wl/2, BR*1.05, 0), (-wl/2, BR*1.05, 0)], [], [(0, 1, 2, 3)]); me.materials.append(warn)
        wo = bpy.data.objects.new('BD_warnstrip', me); link(sc, wo); wo.location = (b['px']*b['d'], b['py']*b['d'], .06); wo.rotation_euler = (0, 0, math.atan2(b['dy'], b['dx']))
        fw0 = int(round(t0*FPS))+1; fw0 = max(1, min(fw0, END))
        spans = []; f_ = fw0
        while f_ < fland:
            spans.append((f_, min(fland, f_+3))); f_ += 6
        spans.append((fland, min(END, fexit)))
        show([wo], [s_ for s_ in spans if s_[0] <= END], END)
        # dust
        if fland <= END:
            for k in range(8):
                a = bsp.uniform(0, 6.283); lx, ly = pos_of(b, -chord)
                puff(lx+math.cos(a)*.8, ly+math.sin(a)*.8, .3, fland, bsp.uniform(.8, 1.4), 20, .9)
            sound_ev.append((fland, 'thud', .7)); sound_ev.append((max(1, fland-12), 'whoosh', .35))
        for f in range(max(fland, 1), min(fexit, END), 2):
            s = -(R+4)+vb*(f/FPS-t0); x, y = pos_of(b, s); puff(x, y, .25, f, .6, 14, .5)
        bshow.append((fland, fexit))
    # ----- shapes -----
    def copytree(o, parent):
        n = o.copy(); n.animation_data_clear(); sc.collection.objects.link(n); n.parent = parent; n.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        for c in o.children:
            if 'Shine' not in c.name: copytree(c, n)
        return n
    def bounds(root):
        lo, hi = Vector((1e9,)*3), Vector((-1e9,)*3)
        def walk(o, m):
            nonlocal lo, hi
            if o.type == 'MESH' and min(o.scale) > 0.01:
                for c in o.bound_box:
                    p = m @ Vector(c); lo = Vector(map(min, lo, p)); hi = Vector(map(max, hi, p))
            for c in o.children: walk(c, m @ c.matrix_parent_inverse @ c.matrix_basis)
        walk(root, root.matrix_basis.Identity(4)); return lo, hi
    bpy.context.view_layer.update()
    def glossy(root, nm):
        def walk(o):
            if o.type == 'MESH' and o.data.materials and o.data.materials[0] and o.data.materials[0].name.startswith('BJ_') and not any(t in o.data.materials[0].name for t in ('Face', 'BJ_w')) and o.name.split('_')[-1].split('.')[0] in ('Ball', 'Body', 'Cube', 'Dice', 'Pyramid', 'Gem', 'Diamond', 'Donut') or (o.type == 'MESH' and '_BJ_' in o.name and 'Ball' in o.name):
                m0 = o.data.materials[0]; col = (.5, .5, .5)
                try:
                    bs = m0.node_tree.nodes['Principled BSDF']; ec = bs.inputs['Emission Color'].default_value; col = tuple(ec[:3])
                except Exception: pass
                srgb = tuple(1.055*c**(1/2.4)-.055 if c > .0031308 else 12.92*c for c in col)
                o.data = o.data.copy(); o.data.materials[0] = pbr('BD_'+nm+'_'+o.name, srgb, .22, .9, 0.0, 1.0, .7)
            for c in o.children: walk(c)
        walk(root)
    roots, s0s, cen, hzs = [], [], [], []
    for k, nm in enumerate(LIB):
        lib = bpy.data.objects['LIB '+nm]; lo, hi = bounds(lib); wl = hi.x-lo.x; s = (2*RB*1.02)/wl
        root = copytree(lib, None); root.name = 'BD '+nm; root.scale = (s, s, s); root.rotation_euler = (0, 0, 0); glossy(root, nm)
        roots.append(root); s0s.append(s); cen.append(((lo+hi)/2)*s); hzs.append((hi.z-lo.z)/2*s)
    hitfr = {}
    for f, i, x, y, bid in sim['hits']: hitfr.setdefault(i, []).append(f)
    for f, x, y, k_ in sim['bumps']: pass
    for i in range(N):
        root = roots[i]; s0 = s0s[i]; xs, ys, zs, sxs, szs, rxs, rys, rzs = [], [], [], [], [], [], [], []
        frames = np.arange(1, END+1)
        for f in range(1, END+1):
            P, out_, sq, scd, vel = hist[f-1]; x, y, Z = P[i]; sx = s0; sz = s0*sq[i]
            vx, vy = vel[i]; rx = max(-.25, min(.25, vy*.03)); ry = max(-.25, min(.25, -vx*.03)); rz = 0.0
            for hf in hitfr.get(i, ()):
                if 0 <= f-hf < 6: u = (f-hf)/6.0; q = math.sin(u*math.pi)*.25; sx *= 1+q; sz *= 1-q
            if out_[i]: rx += (f-ex[i])*.11; ry += (f-ex[i])*.07
            if i == win and f > wf:
                u = min(1.0, (f-wf)/30); e = sm(u); sx = s0*(1+.55*e); sz = sx; Z = Z + abs(math.sin((f-wf)*.2))*1.1*e; rx = ry = 0; rz = math.sin((f-wf)*.15)*.25*e
            fct = sz/s0
            xs.append(x-cen[i].x*(sx/s0)); ys.append(y-cen[i].y*(sx/s0)); zs.append(Z+(hzs[i]-cen[i].z)*fct)
            sxs.append(sx); szs.append(sz); rxs.append(rx); rys.append(ry); rzs.append(rz)
        bag = af(root)
        for a_, v_ in ((0, xs), (1, ys), (2, zs)): keys(bag, 'location', a_, frames, v_)
        keys(bag, 'scale', 0, frames, sxs); keys(bag, 'scale', 1, frames, sxs); keys(bag, 'scale', 2, frames, szs)
        keys(bag, 'rotation_euler', 0, frames, rxs); keys(bag, 'rotation_euler', 1, frames, rys); keys(bag, 'rotation_euler', 2, frames, rzs)
        def scared(f):
            P, out_, sq, scd, vel = hist[f-1]; return scd[i] or out_[i]
        for ch in root.children:
            base = ch.name.split('_')[-1].split('.')[0]
            if base == 'M': m0 = tuple(ch.scale); keys(af(ch), 'scale', 2, frames, [m0[2]*(2.6 if scared(f) else 1.0) for f in range(1, END+1)])
            elif base == 'D' and ch.type == 'MESH':
                bg2 = af(ch)
                for a_ in range(3): keys(bg2, 'scale', a_, frames, [1.0 if scared(f) else 0.0 for f in range(1, END+1)], True)
    # ----- bonk / pop text + sparks at hits -----
    camw = cam
    def popword(body, x, y, z, f, rgb, size=1.5, life=22):
        cu = bpy.data.curves.new('BD_pop', 'FONT'); cu.body = body; cu.size = size; cu.align_x = 'CENTER'; cu.extrude = .06
        cu.materials.append(pbr('BD_pop_%02x%02x%02x' % tuple(int(c*255) for c in rgb), rgb, .4, 0, 2.0))
        o = bpy.data.objects.new('BD_pop', cu); link(sc, o); cc = o.constraints.new('COPY_ROTATION'); cc.target = camw
        o.location = (x, y, z)
        fs = [1, f, f+4, f+life-5, f+life]; vv = [0, 0, 1.25, 1.0, 0]
        for a_ in range(3): keys(af(o), 'scale', a_, fs, vv)
        keys(af(o), 'location', 2, [1, f, f+life], [z, z, z+1.6]); return o
    words = ['BONK!', 'WHAM!', 'OOF!', 'BOING!']
    for k, (f, i, x, y, bid) in enumerate(sim['hits']):
        popword(words[k % 3], x, y-1.2, 4.0, f, (1, .85, .2)); sound_ev.append((f, 'hit', 1.0))
        for j in range(9):
            o = bpy.data.objects.new('BD_spk', spm); link(sc, o); ang = bsp.uniform(0, 6.28); sp_ = bsp.uniform(.12, .32); ff = list(range(f, f+14))
            keys(af(o), 'location', 0, ff, [x+math.cos(ang)*sp_*t for t in range(14)]); keys(af(o), 'location', 1, ff, [y+math.sin(ang)*sp_*t for t in range(14)]); keys(af(o), 'location', 2, ff, [1.2+bsp.uniform(.1, .4)*t-.04*t*t for t in range(14)])
            for a_ in range(3): keys(af(o), 'scale', a_, [1, f-1, f, f+11, f+13], [0, 0, .16, .16, 0])
    for f, i in sim['jumps']:
        sound_ev.append((f, 'boing', .5))
        if sim['jumps'].index((f, i)) % 4 == 0: x, y, Z = hist[f-1][0][i]; popword('BOING!', x, y-1.0, 3.6, f, (.5, 1, .6), 1.1, 18)
    for f, x, y, k_ in sim['bumps']: sound_ev.append((f, 'punch', min(.6, .2+k_*.04)))
    # ----- HUD (camera parented) -----
    def uu(d): return 2*d*(18.0/LENS)/1080.0
    def at(px, py, d): u = uu(d); return Vector(((px-540)*u, (960-py)*u, -d))
    def colm(c): return flat('BD_h_%02x%02x%02x' % tuple(int(v*255) for v in c), c)
    def hbox(px, py, wpx, hpx, rgb, d):
        me = cube_mesh('BD_hud', colm(rgb), wpx*uu(d), hpx*uu(d), .02); o = link(sc, bpy.data.objects.new('BD_hud', me)); o.parent = cam; o.location = at(px+wpx/2, py+hpx/2, d); return o
    def hwords(body, px, py, size, rgb, d=18.0):
        outl = []
        for c, off, dd in ((rgb, .018, d), ((.04, .02, .1), .085, d+.05)):
            cu = bpy.data.curves.new('BD_txt', 'FONT'); cu.body = body; cu.size = size*uu(dd); cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.offset = cu.size*off; cu.materials.append(colm(c))
            o = bpy.data.objects.new('BD_txt', cu); sc.collection.objects.link(o); o.parent = cam; o.location = at(px, py, dd); outl.append(o)
        return outl
    def spans_from(series):
        d = {}; a = 1
        for f in range(2, END+2):
            if f > END or series[f-1] != series[a-1]: d.setdefault(series[a-1], []).append((a, f-1)); a = f
        return d
    hwords('DODGE THE BOULDERS!', 540, 120, 96, (1, .85, .3))
    sphm = [pbr('BD_dot%d' % k, COLS[k], .3, 0, .6) for k in range(N)]; grey = pbr('BD_dotgrey', (.4, .4, .45), .5, 0, .1)
    for k in range(N):
        x, y = 45+(k % 4)*258, 1465+(k//4)*108; hbox(x, y, 240, 96, COLS[k], 20.3); hbox(x+6, y+6, 228, 84, (.1, .07, .24), 20.2)
        e = ex.get(k, END+99); sp_a = [(1, min(END, e-1))]; sp_d = [(e, END)] if e <= END else []
        o1 = K['sphere'](sc, 'BD_dotb', 24*uu(20.0), sphm[k], cam); o1.location = at(x+42, y+48, 20.0); show([o1], sp_a, END)
        show(hwords(NAMES[k], x+150, y+48, 38, COLS[k], 20.0), sp_a, END)
        if sp_d:
            o2 = K['sphere'](sc, 'BD_dotb', 24*uu(20.0), grey, cam); o2.location = at(x+42, y+48, 20.0); show([o2], sp_d, END); show(hwords('OUT', x+150, y+48, 38, (.6, .6, .65), 20.0), sp_d, END)
    cnt = [N]*END
    for k, f in ex.items():
        for g in range(f-1, END): cnt[g] -= 1
    for val, spn in spans_from(cnt).items(): show(hwords('%d LEFT' % val, 540, 1770, 100, (1, 1, 1)), spn, END)
    hwords('Comment your pick!', 540, 1868, 62, (1, 1, 1))
    banner = [('WHO SURVIVES?', (1, .9, .6))]*END
    def put(a, n, text, c):
        for f in range(a, min(END, a+n)+1): banner[f-1] = (text, c)
    for k, f in ex.items(): put(f, 55, '%s GOT BOWLED!' % NAMES[k] if (f, k) in hitset else '%s FELL OFF!' % NAMES[k], COLS[k])
    for f in range(wf, END+1): banner[f-1] = ('%s WINS!' % NAMES[win], COLS[win])
    for val, spn in spans_from(banner).items(): show(hwords(val[0], 540, 260, 104 if 'WINS' in val[0] else (62 if val[0] == 'WHO SURVIVES?' else 78), val[1]), spn, END)
    cm = [pbr('BDCONF%d' % j, c, .5, 0, 1.0) for j, c in enumerate([(1, .3, .3), (.3, .8, 1), (1, .85, .2), (.4, 1, .5), (1, .5, .9), (1, 1, 1)])]
    rc = random.Random(11); d17 = 17.0
    for j in range(140):
        me = bpy.data.meshes.new('BD_cf'); u = uu(d17); me.from_pydata([(-12*u, -7*u, 0), (12*u, -7*u, 0), (12*u, 7*u, 0), (-12*u, 7*u, 0)], [], [(0, 1, 2, 3)]); me.materials.append(cm[j % 6])
        o = link(sc, bpy.data.objects.new('BD_conf', me)); o.parent = cam; o.scale = (.75,)*3
        x0 = rc.uniform(0, 1080); y0 = rc.uniform(-1500, -20); spd = rc.uniform(9, 17); ph = rc.uniform(0, 6); fs_ = np.arange(wf, END+1); bag = af(o)
        pp = [at(x0+30*math.sin((f-wf)*.1+ph), y0+spd*(f-wf), d17) for f in fs_]
        for a_ in range(3): keys(bag, 'location', a_, fs_, [p[a_] for p in pp])
        keys(bag, 'rotation_euler', 0, fs_, [(f-wf)*.18+ph for f in fs_]); keys(bag, 'rotation_euler', 2, fs_, [(f-wf)*.1+ph for f in fs_])
        show([o], [(wf, END)], END)
    sound_ev.append((wf+6, 'win', 1.0))
    # ----- audio -----
    sr = 44100; a = np.zeros(int(sr*END/FPS)+sr*3, np.float32)
    def loadw(nm):
        try:
            w = wave.open(os.path.join(K['SOUND_DIR'], nm)); n = w.getnframes(); ch = w.getnchannels(); sw = w.getsampwidth(); fr = w.getframerate(); raw = w.readframes(n)
            if sw == 1: x = (np.frombuffer(raw, np.uint8).astype(np.float32)-128)/128
            elif sw == 2: x = np.frombuffer(raw, np.int16).astype(np.float32)/32768
            elif sw == 4: x = np.frombuffer(raw, np.int32).astype(np.float32)/2147483648
            else: return None
            if ch > 1: x = x.reshape(-1, ch).mean(1)
            if fr != sr: x = np.interp(np.arange(int(len(x)*sr/fr)), np.arange(len(x))*sr/fr, x).astype(np.float32)
            return x
        except Exception: return None
    def addw(f, x, vol, maxlen=1.2):
        i = int(f/FPS*sr)
        if x is None: return False
        x = x[:int(maxlen*sr)]; e = min(len(x), len(a)-i)
        if e > 0: a[i:i+e] += x[:e]*vol
        return True
    def tone(f, f0, f1, dur, vol, decay=8, square=False):
        n = int(sr*dur); x = np.arange(n)/sr; wv = np.sin(2*np.pi*np.cumsum(np.linspace(f0, f1, n))/sr)
        if square: wv = np.sign(wv)*.5+wv*.5
        i = int(f/FPS*sr)
        if i+n > len(a): return
        a[i:i+n] += (wv*np.exp(-x*decay)*np.minimum(1, x*400)*np.minimum(1, (dur-x)*200)*vol).astype(np.float32)
    oof = loadw('duel_oof.wav'); punch = loadw('duel_punch.wav'); wh = loadw('wave_whoosh.wav'); chime = loadw('duel_chime.wav'); rngn = np.random.RandomState(1)
    for f, kind, vol in sorted(sound_ev):
        if f < 1 or f > END: continue
        if kind == 'hit':
            addw(f, oof, .8*vol, .9); tone(f, 420, 110, .25, .35, 9); tone(f, 200, 70, .3, .3, 7)
        elif kind == 'punch':
            if not addw(f, punch, .35*vol, .4): tone(f, 300, 120, .1, .2*vol, 20)
        elif kind == 'thud':
            tone(f, 95, 38, .45, .4*vol, 7); nz = rngn.randn(int(sr*.3)).astype(np.float32); nz = np.convolve(nz, np.ones(60)/60, 'same'); i = int(f/FPS*sr); e = min(len(nz), len(a)-i); a[i:i+e] += nz[:e]*np.exp(-np.arange(e)/sr*9)*.5*vol
        elif kind == 'whoosh':
            if not addw(f, wh, .25*vol, 1.0): pass
        elif kind == 'boing': tone(f, 260, 760, .2, .3*vol, 6)
        elif kind == 'win':
            if chime is not None: addw(f, chime, .5, 1.5)
            for k_, n_ in enumerate([523, 659, 784, 1047, 784, 1047, 1319]): tone(f+k_*5, n_, n_, .55 if k_ == 6 else .2, .22, 3 if k_ == 6 else 9, True)
    for fl_, fx_ in bshow:
        if fl_ > END: continue
        n = int(sr*(fx_-fl_)/FPS); i = int(fl_/FPS*sr)
        if n <= 0 or i+n > len(a): continue
        nz = rngn.randn(n).astype(np.float32); nz = np.convolve(nz, np.ones(260)/260, 'same'); env = np.minimum(1, np.arange(n)/(.15*sr))*np.minimum(1, np.arange(n)[::-1]/(.2*sr)); a[i:i+n] += nz*env*2.2
    a = a[:int(sr*END/FPS)]; a = a*min(1.0, .6/float(np.abs(a).max()))
    path = os.path.join(K['SOUND_DIR'], 'boulder_dodge.wav')
    with wave.open(path, 'wb') as wv: wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(sr); wv.writeframes((a*32767).astype(np.int16).tobytes())
    se = sc.sequence_editor_create(); se.strips.new_sound('snd', path, 1, 1); K['pack_sounds']()
    r.image_settings.media_type = 'VIDEO'; r.image_settings.file_format = 'FFMPEG'; r.ffmpeg.format = 'MPEG4'; r.ffmpeg.codec = 'H264'; r.ffmpeg.constant_rate_factor = 'HIGH'; r.ffmpeg.audio_codec = 'AAC'
    r.filepath = r'C:\Users\marti\Videos\boulder_dodge_'
    return {'objects': len(sc.collection.all_objects), 'END': END, 'win': win, 'wf': wf, 'exits': sorted(sim['exits']), 'hits': len(sim['hits']), 'jumps': len(sim['jumps'])}
result = build()
