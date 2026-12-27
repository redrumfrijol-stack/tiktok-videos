
import bpy, bmesh, math, random, wave, os, bisect, numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler, noise
G = {}; exec(compile(bpy.data.texts['boulder_build.py'].as_string().replace('result = build()', ''), 'bb', 'exec'), G)
K = G['K']; B = G['B']; SB = G['SB']
CS = {}; exec(compile(bpy.data.texts['castle_sim.py'].as_string(), 'csim', 'exec'), CS)
link, keys, af, show = K['link'], K['curve_keys'], K['action_for'], K['show']
cube_mesh, flat = B['cube_mesh'], B['flat']
pbr, newmat, lin, sm, glassy, rock_mat, island = G['pbr'], G['newmat'], G['lin'], G['sm'], G['glassy'], G['rock_mat'], G['island']
cloud_clump = G['cloud_clump']
FPS = 30; RB = 1.0; R = 10.0; LENS = 42.0; T = 1.1
COLS = G['COLS']; NAMES = G['NAMES']; LIB = G['LIB']
SIMP = dict(r1=3.0, t1=20.0)
WIDE_P = Vector((5.1, -25.6, 18.5)); WIDE_Q = Euler((.977, 0, .197)).to_quaternion()
SEED = 3

def stone_mat(name, ca, cb, sc_=1.0, rnd=True, bump=.5):
    m = newmat(name); nt = m.node_tree; b = nt.nodes['Principled BSDF']; L = nt.links.new
    tc = nt.nodes.new('ShaderNodeTexCoord'); nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 6*sc_; nz.inputs['Detail'].default_value = 7
    nz2 = nt.nodes.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 28*sc_; nz2.inputs['Detail'].default_value = 4
    oi = nt.nodes.new('ShaderNodeObjectInfo'); mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'
    cr = nt.nodes.new('ShaderNodeValToRGB'); cr.color_ramp.elements[0].color = (*ca, 1); cr.color_ramp.elements[1].color = (*cb, 1)
    mu = nt.nodes.new('ShaderNodeMix'); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; mu.inputs[0].default_value = .8
    gr = nt.nodes.new('ShaderNodeValToRGB'); gr.color_ramp.elements[0].position = .25; gr.color_ramp.elements[0].color = (.45, .43, .42, 1); gr.color_ramp.elements[1].position = .6; gr.color_ramp.elements[1].color = (1, 1, 1, 1)
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = .05
    L(tc.outputs['Object'], nz.inputs['Vector']); L(tc.outputs['Object'], nz2.inputs['Vector'])
    L(nz.outputs['Fac'], mx.inputs['Factor']); mx.inputs[6].default_value = (0, 0, 0, 1)
    if rnd: L(oi.outputs['Random'], cr.inputs['Fac'])
    else: L(nz.outputs['Fac'], cr.inputs['Fac'])
    L(cr.outputs['Color'], mu.inputs[6]); L(nz2.outputs['Fac'], gr.inputs['Fac']); L(gr.outputs['Color'], mu.inputs[7]); L(mu.outputs[2], b.inputs['Base Color'])
    L(nz2.outputs['Fac'], bp.inputs['Height']); L(bp.outputs['Normal'], b.inputs['Normal']); b.inputs['Roughness'].default_value = .82
    return m
def brick_mat(name, ca, cb, scale=3.0):
    m = newmat(name); nt = m.node_tree; b = nt.nodes['Principled BSDF']; L = nt.links.new
    tc = nt.nodes.new('ShaderNodeTexCoord'); br = nt.nodes.new('ShaderNodeTexBrick')
    br.inputs['Scale'].default_value = scale; br.inputs['Mortar Size'].default_value = .03; br.inputs['Brick Width'].default_value = .5; br.inputs['Row Height'].default_value = .25
    br.inputs['Color1'].default_value = (*ca, 1); br.inputs['Color2'].default_value = (*cb, 1); br.inputs['Mortar'].default_value = (.12, .11, .1, 1)
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .7; bp.inputs['Distance'].default_value = .04
    L(tc.outputs['Object'], br.inputs['Vector']); L(br.outputs['Color'], b.inputs['Base Color']); L(br.outputs['Fac'], bp.inputs['Height']); L(bp.outputs['Normal'], b.inputs['Normal']); b.inputs['Roughness'].default_value = .85
    return m
def box(sc, name, c, size, mat, rz=0.0, parent=None):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts: v.co.x *= size[0]; v.co.y *= size[1]; v.co.z *= size[2]
    me = bpy.data.meshes.new(name+'_m'); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    o = link(sc, bpy.data.objects.new(name, me), parent); o.location = c; o.rotation_euler[2] = rz; return o
def cyl(sc, name, c, r1, r2, h, mat, seg=20, cap=True):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=cap, segments=seg, radius1=r1, radius2=r2, depth=h)
    me = bpy.data.meshes.new(name+'_m'); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    o = link(sc, bpy.data.objects.new(name, me)); o.location = c; return o
def tile_mesh(ri, ro, dth, mat):
    bm = bmesh.new(); h = dth/2
    def ring(r_in, r_out, z, inset):
        a, b = r_in+inset, r_out-inset; hh = h-inset/((a+b)/2)
        return [bm.verts.new((a*math.cos(-hh), a*math.sin(-hh), z)), bm.verts.new((b*math.cos(-hh), b*math.sin(-hh), z)), bm.verts.new((b*math.cos(hh), b*math.sin(hh), z)), bm.verts.new((a*math.cos(hh), a*math.sin(hh), z))]
    g = .03; ri2, ro2 = ri+g, ro-g
    bot = ring(ri2, ro2, -T, 0); mid = ring(ri2, ro2, -.09, 0); top = ring(ri2, ro2, 0, .09)
    def band(A, Bv):
        for k in range(4):
            f = bm.faces.new((A[k], A[(k+1) % 4], Bv[(k+1) % 4], Bv[k])); f.smooth = False
    band(bot, mid); band(mid, top); bm.faces.new(top[::-1] if False else top); bm.faces.new(bot[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new('CB_tile_m'); bm.to_mesh(me); bm.free(); me.materials.append(mat); return me
def disc_mesh(r, mat, seg=48):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r-.09, depth=T, matrix=Matrix.Translation((0, 0, -T/2)))
    me = bpy.data.meshes.new('CB_disc_m'); bm.to_mesh(me); bm.free(); me.materials.append(mat); return me
def flame_mesh(mat):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=8, radius1=.22, radius2=0.0, depth=.7, matrix=Matrix.Translation((0, 0, .35)))
    me = bpy.data.meshes.new('CB_flame_m'); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    return me
def flag_obj(sc, name, c, w, h, mat, ph):
    bm = bmesh.new(); N = 8
    vs = [[bm.verts.new((i/N*w, 0, -j*h/2)) for j in range(3)] for i in range(N+1)]
    for i in range(N):
        for j in range(2): bm.faces.new((vs[i][j], vs[i+1][j], vs[i+1][j+1], vs[i][j+1]))
    me = bpy.data.meshes.new(name+'_m'); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    for p in me.polygons: p.use_smooth = True
    o = link(sc, bpy.data.objects.new(name, me)); o.location = c
    md = o.modifiers.new('wave', 'WAVE'); md.use_normal = True; md.use_x = True; md.use_y = False; md.height = .35; md.width = 1.4; md.speed = .22; md.time_offset = ph; md.narrowness = 1.8; md.use_cyclic = True
    vg = o.vertex_groups.new(name='pin'); vg.add([v.index for v in me.vertices if v.co.x < .01], 1.0, 'REPLACE'); md.vertex_group = 'pin'; md.invert_vertex_group = True
    return o

def build():
    sim = CS['simulate'](SEED, **SIMP); assert sim
    hist = sim['hist']; SEND = sim['last']; win, wf = sim['win']; N = 8
    ex = {}
    for f, i in sim['exits']: ex[i] = f
    reff = sim['reff']
    # ---------- timeline with slow-mo ----------
    atk = sim['lastatk']; ev = []
    for i, fe in sorted(ex.items(), key=lambda kv: kv[1]):
        a = atk.get(i); fa = a[0] if a and fe-a[0] <= 60 else fe-10
        ev.append(dict(v=i, a=fa-4, b=fa+16, fe=fe))
    merged = []
    for e in ev:
        if merged and e['a'] <= merged[-1]['b']+6: merged[-1]['b'] = e['b']; merged[-1]['v'] = e['v']
        else: merged.append(dict(e))
    def speed(s):
        w = 0.0
        for e in merged:
            if e['a']-5 <= s <= e['b']+5: w = max(w, min(1.0, (s-(e['a']-5))/5.0, ((e['b']+5)-s)/5.0))
        return 1.0-.6*sm(w)
    ENDS = min(SEND, wf+62)
    S = []; s = 1.0
    while s <= ENDS: S.append(s); s += speed(s)
    OUT = len(S)
    def o_of(fs): return max(1, min(OUT, bisect.bisect_left(S, fs)+1))
    name = 'CastleBrawl'
    old = bpy.data.scenes.get(name)
    if old:
        for o in list(old.collection.all_objects): bpy.data.objects.remove(o)
        bpy.data.scenes.remove(old)
    sc = bpy.data.scenes.new(name); src = bpy.data.scenes['BarJump2']
    r = sc.render; r.engine = src.render.engine; r.resolution_x, r.resolution_y, r.fps = 1080, 1920, 30
    sc.frame_start, sc.frame_end = 1, OUT; sc.view_settings.view_transform = 'Standard'; sc.view_settings.exposure = -.4
    try: sc.eevee.taa_render_samples = 24
    except Exception: pass
    for a_, v_ in (('use_raytracing', True), ('use_gtao', True), ('use_shadows', True)):
        try: setattr(sc.eevee, a_, v_)
        except Exception: pass
    # world
    w = bpy.data.worlds.new('CB_World'); w.use_nodes = True; nt = w.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputWorld'); bg = nt.nodes.new('ShaderNodeBackground'); tc = nt.nodes.new('ShaderNodeTexCoord'); sp = nt.nodes.new('ShaderNodeSeparateXYZ'); mr = nt.nodes.new('ShaderNodeMapRange'); cr = nt.nodes.new('ShaderNodeValToRGB')
    mr.inputs['From Min'].default_value = -.15; mr.inputs['From Max'].default_value = .75
    e = cr.color_ramp.elements; e[0].position = 0; e[0].color = (.98, .72, .52, 1); e[1].position = 1; e[1].color = (.18, .32, .8, 1)
    cr.color_ramp.elements.new(.45).color = (.62, .66, .9, 1)
    L = nt.links.new; L(tc.outputs['Generated'], sp.inputs[0]); L(sp.outputs['Z'], mr.inputs['Value']); L(mr.outputs[0], cr.inputs['Fac']); L(cr.outputs['Color'], bg.inputs['Color']); L(bg.outputs[0], out.inputs[0]); sc.world = w
    sun = bpy.data.objects.new('CB_Sun', bpy.data.lights.new('CB_Sun', 'SUN')); link(sc, sun); sun.data.energy = 3.4; sun.data.angle = .03; sun.data.color = (1, .88, .72); sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(-30))
    fill = bpy.data.objects.new('CB_Fill', bpy.data.lights.new('CB_Fill', 'SUN')); link(sc, fill); fill.data.energy = .55; fill.data.color = (.7, .8, 1); fill.rotation_euler = (math.radians(70), 0, math.radians(140))
    cd = bpy.data.cameras.new('CB_Cam'); cam = link(sc, bpy.data.objects.new('CB_Cam', cd)); cd.sensor_fit = 'HORIZONTAL'; cd.sensor_width = 36; cd.lens = LENS; cd.clip_end = 700; sc.camera = cam
    rg = random.Random(7)
    # ---------- materials ----------
    m_tile = stone_mat('CB_tile', (.30, .29, .30), (.62, .58, .52), 1.0, True, .6)
    m_tile2 = stone_mat('CB_tile2', (.22, .24, .30), (.48, .5, .58), 1.0, True, .6)
    m_core = stone_mat('CB_core', (.2, .2, .22), (.35, .34, .34), .7, False, .8)
    m_rock = rock_mat('CB_rock', 1.0); m_rockfar = rock_mat('CB_rock_far', .5)
    m_wall = brick_mat('CB_wall', (.62, .58, .52), (.5, .47, .43), 5.0)
    m_roof = pbr('CB_roof', (.75, .12, .1), .45, .3); m_gold = pbr('CB_gold', (1, .75, .2), .25, 0, 0, 1, .9)
    m_dark = pbr('CB_dark', (.05, .04, .05), .9); m_win = pbr('CB_win', (1, .7, .3), .4, 0, 3.0)
    m_flame = pbr('CB_flame', (1, .45, .08), .5, 0, 6.0); m_flag = pbr('CB_flag', (.85, .1, .12), .7); m_flag2 = pbr('CB_flag2', (.15, .3, .85), .7)
    m_wood = pbr('CB_wood', (.25, .14, .07), .85)
    m_red = pbr('CB_embred', (.55, .05, .08), .6)
    # ---------- arena ----------
    core = island(sc, 'CB_Core', 3.7, 15.0, 5, m_core, m_rock, 56); core.location = (0, 0, -T+.01)
    disc = link(sc, bpy.data.objects.new('CB_Disc', disc_mesh(3.05, m_core)))
    for rr, mm, zz in ((2.6, m_gold, .02), (2.35, m_red, .03), (1.0, m_gold, .04)):
        o = cyl(sc, 'CB_emb', (0, 0, zz), rr, rr, .02, mm, 48)
    RE = [3.0, 4.2, 5.4, 6.6, 7.8, 9.0, 10.2]; tiles = []
    dust_m = glassy('CB_dust', (.7, .65, .6), .4, .1)
    dproto = K['sphere'](sc, 'CB_dp', 1.0, dust_m, None, 10, 6); dmesh = dproto.data; bpy.data.objects.remove(dproto)
    spk = pbr('CB_spark', (1, .9, .4), .4, 0, 4.0); sproto = K['sphere'](sc, 'CB_sp', 1.0, spk, None, 8, 5); smesh = sproto.data; bpy.data.objects.remove(sproto)
    def puff(x, y, z, f, size, life=18, rise=.8, mesh=None):
        o = bpy.data.objects.new('CB_puff', mesh or dmesh); link(sc, o); o.location = (x, y, z)
        for a_ in range(3): keys(af(o), 'scale', a_, [1, max(1, f-1), f, f+int(life*.35), f+life], [0, 0, size*.5, size, 0])
        keys(af(o), 'location', 2, [1, f, f+life], [z, z, z+rise]); return o
    for k in range(len(RE)-1):
        ri, ro = RE[k], RE[k+1]; mid = (ri+ro)/2; nk = int(math.ceil(2*math.pi*mid/2.3)); dth = 2*math.pi/nk; off = rg.uniform(0, 6.28)
        me = tile_mesh(ri, ro, dth, m_tile if k % 2 == 0 else m_tile2)
        for j in range(nk):
            o = link(sc, bpy.data.objects.new('CB_tile', me)); ang = off+j*dth; o.rotation_euler[2] = ang
            fs = next((f for f in range(1, len(reff)+1) if reff[f-1] < ro-.5), None)
            tiles.append((o, ang, mid, fs, k))
    for (o, ang, mid, fs, k) in tiles:
        if fs is None: continue
        fs = fs+rg.randint(0, 6); fo = o_of(fs); frs = list(range(max(1, fo-10), fo+60)); n = len(frs)
        vz = 0.0; z = 0.0; X = []; Y = []; Zl = []; RX = []; RY = []; RZ = []
        axx, axy, axz = rg.uniform(-3, 3), rg.uniform(-3, 3), rg.uniform(-2, 2); dr = rg.uniform(.5, 2.5)
        for q, f in enumerate(frs):
            if f < fo:
                u = (f-(fo-10))/10.0; sh = .05*u
                X.append(rg.uniform(-sh, sh)); Y.append(rg.uniform(-sh, sh)); Zl.append(rg.uniform(-sh, sh)*.5); RX.append(0); RY.append(0); RZ.append(ang)
            else:
                tt = (f-fo)/FPS; vz = -32*tt; z = -.5*32*tt*tt
                X.append(math.cos(ang)*dr*tt); Y.append(math.sin(ang)*dr*tt); Zl.append(z); RX.append(axx*tt); RY.append(axy*tt); RZ.append(ang+axz*tt)
        bag = af(o); fr_ = np.array(frs, dtype=np.float32)
        keys(bag, 'location', 0, fr_, X); keys(bag, 'location', 1, fr_, Y); keys(bag, 'location', 2, fr_, Zl)
        keys(bag, 'rotation_euler', 0, fr_, RX); keys(bag, 'rotation_euler', 1, fr_, RY); keys(bag, 'rotation_euler', 2, fr_, RZ)
        show([o], [(1, min(OUT, fo+58))], OUT)
        for q in range(2): a_ = rg.uniform(-.2, .2); puff(math.cos(ang+a_)*mid, math.sin(ang+a_)*mid, -.3, fo, rg.uniform(.7, 1.2), 22, 1.0)
    # ---------- castle & environment ----------
    cx, cy, cz = 0.0, 62.0, 4.0
    ik = island(sc, 'CB_KeepIsland', 21, 18, 21, m_wall, m_rockfar, 72); ik.location = (cx, cy, cz)
    keepz = cz+8
    box(sc, 'CB_keep', (cx, cy, keepz), (15, 10, 16), m_wall)
    box(sc, 'CB_keep_top', (cx, cy, keepz+8.3), (16, 11, .8), m_wall)
    for i in range(10):
        box(sc, 'CB_mer', (cx-7+i*1.55, cy-5.2, keepz+9.3), (.9, .9, 1.2), m_wall); box(sc, 'CB_mer', (cx-7+i*1.55, cy+5.2, keepz+9.3), (.9, .9, 1.2), m_wall)
    box(sc, 'CB_gate', (cx, cy-5.05, cz+3), (4.2, .5, 6), m_dark); box(sc, 'CB_gate2', (cx, cy-5.0, cz+6.3), (4.2, .5, .1), m_wood)
    for i in range(3):
        for jx in (-5, 5): box(sc, 'CB_window', (cx+jx, cy-5.05, keepz+(i-.5)*4.2+1), (1.0, .3, 1.8), m_win)
    for sx in (-8.8, 8.8):
        for sy in (-5.6, 5.6):
            th = 24 if sy < 0 else 20
            cyl(sc, 'CB_tower', (cx+sx, cy+sy, cz+th/2-.5), 2.6, 2.6, th, m_wall, 24)
            cyl(sc, 'CB_tcap', (cx+sx, cy+sy, cz+th-.5+.2), 3.0, 3.0, .6, m_wall, 24)
            cyl(sc, 'CB_roof', (cx+sx, cy+sy, cz+th+2.5), 3.2, 0.0, 6.0, m_roof, 24)
            cyl(sc, 'CB_pole', (cx+sx, cy+sy, cz+th+7.2), .07, .07, 3.0, m_wood, 6)
            flag_obj(sc, 'CB_flag', (cx+sx+.05, cy+sy, cz+th+8.4), 2.4, 1.3, m_flag if sx < 0 else m_flag2, rg.uniform(0, 6))
            for q in range(3): box(sc, 'CB_slit', (cx+sx, cy+sy-2.55 if sy < 0 else cy+sy+2.55, cz+th*(.35+.22*q)), (.35, .2, 1.1), m_win)
    torch_pos = [(cx-3.2, cy-5.6, cz+2.2), (cx+3.2, cy-5.6, cz+2.2)]
    flames = []
    fm = flame_mesh(m_flame)
    for (tx, ty, tz) in torch_pos:
        cyl(sc, 'CB_torch', (tx, ty, tz), .12, .09, 1.4, m_wood, 6)
        fo = link(sc, bpy.data.objects.new('CB_flame', fm)); fo.location = (tx, ty, tz+.7); flames.append(fo)
    # far islands: towers + trees
    trunk = pbr('CB_trunk', (.25, .15, .08), .9); leaf = [pbr('CB_leaf%d' % k, c, .8) for k, c in enumerate([(.1, .38, .08), (.14, .45, .1), (.08, .3, .06)])]
    grass = G['grass_mat']()
    ISL = [(-28, 30, -3, 6, 9, 'tower'), (30, 34, 2, 8, 11, 'tree'), (38, 8, -9, 5, 8, 'tree'), (-40, 10, -13, 7, 9, 'tower'), (-34, 62, 12, 8, 10, 'tree'), (40, 60, 8, 8, 10, 'tower'), (0, 100, 18, 12, 14, 'tree'), (-50, 42, 2, 8, 10, 'tree'), (22, 18, -24, 4, 6, 'tree')]
    for k, (x, y, z, rr, dp, kind) in enumerate(ISL):
        o = island(sc, 'CB_FarIsle%d' % k, rr, dp, 10+k, grass, m_rockfar, 56); o.location = (x, y, z); o.rotation_euler[2] = rg.uniform(0, 6.28)
        if kind == 'tower':
            hh = rr*1.3; cyl(sc, 'CB_ft', (x, y, z+hh/2), rr*.28, rr*.28, hh, m_wall, 16); cyl(sc, 'CB_ftr', (x, y, z+hh+rr*.4), rr*.36, 0, rr*.9, m_roof, 16)
            cyl(sc, 'CB_fpole', (x, y, z+hh+rr*1.1), .06, .06, 2.0, m_wood, 6); flag_obj(sc, 'CB_flag', (x+.05, y, z+hh+rr*1.1+.9), 1.6, .9, m_flag, rg.uniform(0, 6))
        else:
            for t in range(max(2, int(rr*.6))):
                a = rg.uniform(0, 6.283); d = rr*.7*math.sqrt(rg.random()); tx, ty = x+d*math.cos(a), y+d*math.sin(a); h = rg.uniform(1.6, 2.6)*rr/6
                tr = K['sphere'](sc, 'CB_tr', 1, trunk, None, 6, 4); tr.location = (tx, ty, z+h*.5); tr.scale = (.22*rr/6, .22*rr/6, h*.5)
                for q in range(3):
                    lv = K['sphere'](sc, 'CB_lv', 1, leaf[(t+q) % 3], None, 10, 6); s_ = (1.5-.25*q)*rr/6*rg.uniform(.9, 1.2); lv.location = (tx+rg.uniform(-.3, .3), ty+rg.uniform(-.3, .3), z+h+q*.9*rr/6); lv.scale = (s_, s_, s_*.85)
    cl = pbr('CB_cloud', (.99, .93, .88), 1.0, 0, .1)
    cmesh = bpy.data.meshes.new('CB_cloud_m'); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0); bm.to_mesh(cmesh); bm.free(); cmesh.materials.append(cl)
    for p in cmesh.polygons: p.use_smooth = True
    for k in range(22): cloud_clump(sc, 'CB_cl', rg.uniform(-90, 90), rg.uniform(-30, 110), rg.uniform(-38, -26), rg.uniform(5, 9), cl, rg, cmesh)
    for k in range(14): cloud_clump(sc, 'CB_clh', rg.choice([-1, 1])*rg.uniform(55, 110), rg.uniform(40, 130), rg.uniform(-10, 22), rg.uniform(5, 9), cl, rg, cmesh)
    # flame flicker
    for q, fo in enumerate(flames):
        frs = list(range(1, OUT+1)); fr_ = np.array(frs, dtype=np.float32); r2 = random.Random(q)
        sz = [1+.25*math.sin(f*.9+q)+r2.uniform(-.15, .15) for f in frs]
        keys(af(fo), 'scale', 0, fr_, [1+.1*(v-1) for v in sz]); keys(af(fo), 'scale', 1, fr_, [1+.1*(v-1) for v in sz]); keys(af(fo), 'scale', 2, fr_, sz)
    # birds
    bm_ = pbr('CB_bird', (.08, .08, .1), .8)
    for q in range(6):
        wing = bpy.data.meshes.new('CB_wing'); wing.from_pydata([(0, 0, 0), (1.6, -.2, 0), (.2, .5, 0)], [], [(0, 1, 2)]); wing.materials.append(bm_)
        root = bpy.data.objects.new('CB_bird', None); link(sc, root); wl = link(sc, bpy.data.objects.new('CB_wl', wing), root); wr = link(sc, bpy.data.objects.new('CB_wr', wing), root); wr.scale = (-1, 1, 1)
        for o_ in (wl, wr): o_.scale = (o_.scale[0]*.9, .9, .9)
        cxy = (rg.uniform(-30, 30), rg.uniform(20, 60), rg.uniform(10, 26)); rad = rg.uniform(10, 22); sp_ = rg.uniform(.01, .02); ph = rg.uniform(0, 6)
        frs = list(range(1, OUT+1)); fr_ = np.array(frs, dtype=np.float32)
        keys(af(root), 'location', 0, fr_, [cxy[0]+rad*math.cos(ph+f*sp_) for f in frs]); keys(af(root), 'location', 1, fr_, [cxy[1]+rad*.5*math.sin(ph+f*sp_) for f in frs]); keys(af(root), 'location', 2, fr_, [cxy[2]+math.sin(f*.05+ph)*1.5 for f in frs])
        keys(af(root), 'rotation_euler', 2, fr_, [ph+f*sp_+1.57 for f in frs])
        keys(af(wl), 'rotation_euler', 1, fr_, [.5*math.sin(f*.5+ph) for f in frs]); keys(af(wr), 'rotation_euler', 1, fr_, [-.5*math.sin(f*.5+ph) for f in frs])
    # ---------- shapes ----------
    def copytree(o, parent):
        n = o.copy(); n.animation_data_clear(); sc.collection.objects.link(n); n.parent = parent; n.matrix_parent_inverse = o.matrix_parent_inverse.copy()
        for c in o.children:
            if 'Shine' not in c.name and c.name.split('_')[-1].split('.')[0] not in ('Pip', 'Band'): copytree(c, n)
        return n
    def bounds(root):
        lo, hi = Vector((1e9,)*3), Vector((-1e9,)*3)
        def walk(o, m):
            nonlocal lo, hi
            if o.type == 'MESH' and min(o.scale) > 0.01:
                for c in o.bound_box:
                    p = m @ Vector(c); lo = Vector(map(min, lo, p)); hi = Vector(map(max, hi, p))
            for c in o.children: walk(c, m @ c.matrix_parent_inverse @ c.matrix_basis)
        walk(root, Matrix.Identity(4)); return lo, hi
    bpy.context.view_layer.update()
    def glossy(root, nm):
        def walk(o):
            if o.type == 'MESH' and o.data.materials and o.data.materials[0] and o.data.materials[0].name.startswith('BJ_') and ('Face' not in o.data.materials[0].name) and ('Ball' in o.name or o.name.split('_')[-1].split('.')[0] in ('Body', 'Cube', 'Dice', 'Pyramid', 'Gem', 'Diamond', 'Donut')):
                m0 = o.data.materials[0]; col = (.5, .5, .5)
                try: bs = m0.node_tree.nodes['Principled BSDF']; col = tuple(bs.inputs['Emission Color'].default_value[:3])
                except Exception: pass
                srgb = tuple(1.055*c**(1/2.4)-.055 if c > .0031308 else 12.92*c for c in col)
                o.data = o.data.copy(); o.data.materials[0] = pbr('CB_'+nm+'_'+o.name, srgb, .22, .9, 0.0, 1.0, .7)
            for c in o.children: walk(c)
        walk(root)
    roots, s0s, cen, hzs = [], [], [], []
    for k, nm in enumerate(LIB):
        lib = bpy.data.objects['LIB '+nm]; lo, hi = bounds(lib); wl_ = hi.x-lo.x; s_ = (2*RB*1.02)/wl_
        root = copytree(lib, None); root.name = 'CB '+nm; root.scale = (s_, s_, s_); root.rotation_euler = (0, 0, 0); glossy(root, nm)
        roots.append(root); s0s.append(s_); cen.append(((lo+hi)/2)*s_); hzs.append((hi.z-lo.z)/2*s_)
    # samplers
    def lerp(a, b, t): return a+(b-a)*t
    def samp(i, s):
        a = int(math.floor(s)); t = s-a; a = max(1, min(SEND, a)); b = min(SEND, a+1)
        Pa, oa, qa, sa, va = hist[a-1]; Pb, ob, qb, sb, vb = hist[b-1]
        x = lerp(Pa[i][0], Pb[i][0], t); y = lerp(Pa[i][1], Pb[i][1], t); z = lerp(Pa[i][2], Pb[i][2], t)
        return x, y, z, lerp(qa[i], qb[i], t), oa[i], sa[i], (lerp(va[i][0], vb[i][0], t), lerp(va[i][1], vb[i][1], t))
    # impulses from bumps -> nearest two shapes
    kicks = {i: [] for i in range(N)}
    for (f, bx, by, kk) in sim['bumps']:
        P = hist[min(SEND, f)-1][0]; d = sorted(range(N), key=lambda i: (P[i][0]-bx)**2+(P[i][1]-by)**2)[:2]
        for i in d:
            dx, dy = P[i][0]-bx, P[i][1]-by; l = math.hypot(dx, dy)+1e-6
            kicks[i].append((o_of(f), min(1.0, kk/8.0), dx/l, dy/l))
    hitfr = set(o_of(f) for f, i in sim['exits'])
    for i in range(N):
        root = roots[i]; s0 = s0s[i]; ks = sorted(kicks[i]); kp = 0
        sq = 0.0; sqv = 0.0; tx = 0.0; txv = 0.0; ty = 0.0; tyv = 0.0; yw = 0.0; ywv = 0.0
        L_ = {k: [] for k in ('x', 'y', 'z', 'sx', 'sz', 'rx', 'ry', 'rz')}
        for o in range(1, OUT+1):
            sidx = S[o-1]; x, y, Z, sqz, outf, scd, (vx, vy) = samp(i, sidx)
            while kp < len(ks) and ks[kp][0] <= o:
                _, st, dx, dy = ks[kp]; sqv += -.9*st; txv += dy*2.4*st; tyv += -dx*2.4*st; ywv += (dx-dy)*1.2*st; kp += 1
            ttx, tty = max(-.3, min(.3, vy*.035)), max(-.3, min(.3, -vx*.035))
            for _ in range(3):
                dt = 1/90.0
                sqv += (-60*sq-5.5*sqv)*dt; sq += sqv*dt
                txv += (60*(ttx-tx)-5*txv)*dt; tx += txv*dt; tyv += (60*(tty-ty)-5*tyv)*dt; ty += tyv*dt; ywv += (-50*yw-4.5*ywv)*dt; yw += ywv*dt
            squash = sqz+sq*.5
            sx = s0*(1+(1-squash)*.5*(1 if squash < 1 else .6)); sz = s0*squash
            rx, ry, rz = tx, ty, yw
            if outf:
                fe = ex[i]; ds = max(0.0, sidx-fe); rx += ds*.11; ry += ds*.07
            if i == win and sidx > wf:
                u = min(1.0, (sidx-wf)/30); e_ = sm(u); sx = s0*(1+.5*e_); sz = sx; Z = Z+abs(math.sin((sidx-wf)*.2))*1.1*e_; rx = ry = 0; rz = math.sin((sidx-wf)*.15)*.25*e_
            fct = sz/s0
            L_['x'].append(x-cen[i].x*(sx/s0)); L_['y'].append(y-cen[i].y*(sx/s0)); L_['z'].append(Z+(hzs[i]-cen[i].z)*fct); L_['sx'].append(sx); L_['sz'].append(sz); L_['rx'].append(rx); L_['ry'].append(ry); L_['rz'].append(rz)
        bag = af(root); fr = np.arange(1, OUT+1)
        for a_, kk in ((0, 'x'), (1, 'y'), (2, 'z')): keys(bag, 'location', a_, fr, L_[kk])
        keys(bag, 'scale', 0, fr, L_['sx']); keys(bag, 'scale', 1, fr, L_['sx']); keys(bag, 'scale', 2, fr, L_['sz'])
        for a_, kk in ((0, 'rx'), (1, 'ry'), (2, 'rz')): keys(bag, 'rotation_euler', a_, fr, L_[kk])
        scared_o = [samp(i, S[o-1])[5] or samp(i, S[o-1])[4] for o in range(1, OUT+1)]
        for ch in root.children:
            base = ch.name.split('_')[-1].split('.')[0]
            if base == 'M': m0 = tuple(ch.scale); keys(af(ch), 'scale', 2, fr, [m0[2]*(2.6 if v else 1.0) for v in scared_o])
            elif base == 'D' and ch.type == 'MESH':
                bg2 = af(ch)
                for a_ in range(3): keys(bg2, 'scale', a_, fr, [1.0 if v else 0.0 for v in scared_o], True)
    # ---------- hit fx ----------
    bsp = random.Random(9)
    def popword(body, x, y, z, f, rgb, size=1.5, life=22):
        cu = bpy.data.curves.new('CB_pop', 'FONT'); cu.body = body; cu.size = size; cu.align_x = 'CENTER'; cu.extrude = .06
        cu.materials.append(pbr('CB_pop_%02x%02x%02x' % tuple(int(c*255) for c in rgb), rgb, .4, 0, 2.0))
        o = bpy.data.objects.new('CB_pop', cu); link(sc, o); cc = o.constraints.new('COPY_ROTATION'); cc.target = cam; o.location = (x, y, z)
        for a_ in range(3): keys(af(o), 'scale', a_, [1, f, f+4, f+life-5, f+life], [0, 0, 1.25, 1.0, 0])
        keys(af(o), 'location', 2, [1, f, f+life], [z, z, z+1.6])
    words = ['BONK!', 'WHAM!', 'POW!', 'OOF!']; sound_ev = []; hitlist = []
    for n_, (f, bx, by, kk) in enumerate(sim['bumps']):
        fo = o_of(f)
        if kk < 4: continue
        hitlist.append((fo, kk, bx, by))
        if n_ % 2 == 0 or kk > 8: popword(words[n_ % 4], bx, by-1.2, 3.6, fo, (1, .85, .2), 1.3, 20)
        sound_ev.append((fo, 'hit', min(1.0, kk/9)))
        for j in range(8):
            o = bpy.data.objects.new('CB_spk', smesh); link(sc, o); ang = bsp.uniform(0, 6.28); sp_ = bsp.uniform(.1, .3); ff = list(range(fo, fo+14))
            keys(af(o), 'location', 0, ff, [bx+math.cos(ang)*sp_*t for t in range(14)]); keys(af(o), 'location', 1, ff, [by+math.sin(ang)*sp_*t for t in range(14)]); keys(af(o), 'location', 2, ff, [1.1+bsp.uniform(.1, .4)*t-.04*t*t for t in range(14)])
            for a_ in range(3): keys(af(o), 'scale', a_, [1, fo-1, fo, fo+11, fo+13], [0, 0, .14, .14, 0])
    for f, i in sim['jumps']: sound_ev.append((o_of(f), 'boing', .4))
    for f, i in sim['exits']: sound_ev.append((o_of(f), 'ko', 1.0))
    for (o, ang, mid, fs, k) in tiles:
        if fs is not None: sound_ev.append((o_of(fs), 'crumble', .5))
    sound_ev.append((o_of(wf)+6, 'win', 1.0))
    # ---------- camera ----------
    evs = [dict(v=e['v'], a=o_of(e['a']), b=o_of(e['b'])) for e in merged]
    weights = []; vict = []
    for o in range(1, OUT+1):
        bw, bv = 0.0, None
        for e in evs:
            if o < e['a']-12: ww = 0
            elif o < e['a']: ww = sm((o-(e['a']-12))/12.0)
            elif o <= e['b']: ww = 1.0
            else: ww = 1-sm((o-e['b'])/22.0)
            if ww > bw: bw, bv = ww, e['v']
        wo = o_of(wf)
        if o >= wo-4:
            ww = sm((o-(wo-4))/14.0)
            if ww > bw or True: bw, bv = max(bw, ww) if ww >= bw else bw, (win if ww >= bw else bv)
        weights.append(bw); vict.append(bv if bv is not None else win)
    sm_p = None; Ps = []; Qs = []
    for o in range(1, OUT+1):
        wgt = weights[o-1]; v = vict[o-1]; x, y, z, *_ = samp(v, S[o-1])
        tgtP = Vector((x+1.3, y-6.2, z+2.0+1.0)); tgtT = Vector((x, y, z+1.1))
        if sm_p is None: sm_p = tgtP.copy()
        sm_p = sm_p.lerp(tgtP, .4); Pc = sm_p
        P = WIDE_P.lerp(Pc, wgt); d = (tgtT-Pc).normalized(); Qc = d.to_track_quat('-Z', 'Y'); Q = WIDE_Q.slerp(Qc, wgt)
        sh = Vector((0, 0, 0))
        for (fo, kk, bx, by) in hitlist:
            df = o-fo
            if 0 <= df < 10:
                a_ = .35*min(1.0, kk/9)*math.exp(-df/2.8); sh += Vector((math.sin(df*9.1), math.cos(df*7.3), math.sin(df*5.7)))*a_
        Ps.append(P+sh); Qs.append(Q)
    cam.rotation_mode = 'QUATERNION'; bagc = af(cam); fr = np.arange(1, OUT+1)
    for a_ in range(3): keys(bagc, 'location', a_, fr, [p[a_] for p in Ps])
    for a_ in range(4): keys(bagc, 'rotation_quaternion', a_, fr, [q[a_] for q in Qs])
    # ---------- HUD ----------
    def uu(d): return 2*d*(18.0/LENS)/1080.0
    def at(px, py, d): u = uu(d); return Vector(((px-540)*u, (960-py)*u, -d))
    def colm(c): return flat('CB_h_%02x%02x%02x' % tuple(int(v*255) for v in c), c)
    def hbox(px, py, wpx, hpx, rgb, d):
        me = cube_mesh('CB_hud', colm(rgb), wpx*uu(d), hpx*uu(d), .02); o = link(sc, bpy.data.objects.new('CB_hud', me)); o.parent = cam; o.location = at(px+wpx/2, py+hpx/2, d); return o
    def hwords(body, px, py, size, rgb, d=18.0):
        outl = []
        for c, off, dd in ((rgb, .018, d), ((.04, .02, .1), .085, d+.05)):
            cu = bpy.data.curves.new('CB_txt', 'FONT'); cu.body = body; cu.size = size*uu(dd); cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.offset = cu.size*off; cu.materials.append(colm(c))
            o = bpy.data.objects.new('CB_txt', cu); sc.collection.objects.link(o); o.parent = cam; o.location = at(px, py, dd); outl.append(o)
        return outl
    def spans_from(series):
        d = {}; a = 1
        for f in range(2, OUT+2):
            if f > OUT or series[f-1] != series[a-1]: d.setdefault(series[a-1], []).append((a, f-1)); a = f
        return d
    hwords('CASTLE BRAWL!', 540, 120, 110, (1, .85, .3))
    sphm = [pbr('CB_dot%d' % k, COLS[k], .3, 0, .6) for k in range(N)]; grey = pbr('CB_dotgrey', (.4, .4, .45), .5, 0, .1)
    exo = {i: o_of(f) for i, f in ex.items()}
    for k in range(N):
        x, y = 45+(k % 4)*258, 1465+(k//4)*108; hbox(x, y, 240, 96, COLS[k], 20.3); hbox(x+6, y+6, 228, 84, (.1, .07, .24), 20.2)
        e_ = exo.get(k, OUT+99); sp_a = [(1, min(OUT, e_-1))]; sp_d = [(e_, OUT)] if e_ <= OUT else []
        o1 = K['sphere'](sc, 'CB_dotb', 24*uu(20.0), sphm[k], cam); o1.location = at(x+42, y+48, 20.0); show([o1], sp_a, OUT)
        show(hwords(NAMES[k], x+150, y+48, 38, COLS[k], 20.0), sp_a, OUT)
        if sp_d:
            o2 = K['sphere'](sc, 'CB_dotb', 24*uu(20.0), grey, cam); o2.location = at(x+42, y+48, 20.0); show([o2], sp_d, OUT); show(hwords('OUT', x+150, y+48, 38, (.6, .6, .65), 20.0), sp_d, OUT)
    cnt = [N]*OUT
    for k, e_ in exo.items():
        for g in range(e_-1, OUT): cnt[g] -= 1
    for val, spn in spans_from(cnt).items(): show(hwords('%d LEFT' % val, 540, 1770, 100, (1, 1, 1)), spn, OUT)
    hwords('Comment your pick!', 540, 1868, 62, (1, 1, 1))
    banner = [('WHO SURVIVES?', (1, .9, .6))]*OUT
    def put(a, n, text, c):
        for f in range(a, min(OUT, a+n)+1): banner[f-1] = (text, c)
    for k, e_ in exo.items(): put(e_, 60, '%s KNOCKED OUT!' % NAMES[k], COLS[k])
    for f in range(o_of(wf), OUT+1): banner[f-1] = ('%s WINS!' % NAMES[win], COLS[win])
    for val, spn in spans_from(banner).items(): show(hwords(val[0], 540, 260, 104 if 'WINS' in val[0] else (62 if val[0] == 'WHO SURVIVES?' else 70), val[1]), spn, OUT)
    cm = [pbr('CBCONF%d' % j, c, .5, 0, 1.0) for j, c in enumerate([(1, .3, .3), (.3, .8, 1), (1, .85, .2), (.4, 1, .5), (1, .5, .9), (1, 1, 1)])]
    rc = random.Random(11); d17 = 17.0; wo = o_of(wf)
    for j in range(120):
        me = bpy.data.meshes.new('CB_cf'); u = uu(d17); me.from_pydata([(-12*u, -7*u, 0), (12*u, -7*u, 0), (12*u, 7*u, 0), (-12*u, 7*u, 0)], [], [(0, 1, 2, 3)]); me.materials.append(cm[j % 6])
        o = link(sc, bpy.data.objects.new('CB_conf', me)); o.parent = cam; o.scale = (.75,)*3
        x0 = rc.uniform(0, 1080); y0 = rc.uniform(-1500, -20); spd = rc.uniform(9, 17); ph = rc.uniform(0, 6); fs_ = np.arange(wo, OUT+1); bag = af(o)
        pp = [at(x0+30*math.sin((f-wo)*.1+ph), y0+spd*(f-wo), d17) for f in fs_]
        for a_ in range(3): keys(bag, 'location', a_, fs_, [p[a_] for p in pp])
        keys(bag, 'rotation_euler', 0, fs_, [(f-wo)*.18+ph for f in fs_]); keys(bag, 'rotation_euler', 2, fs_, [(f-wo)*.1+ph for f in fs_])
        show([o], [(wo, OUT)], OUT)
    # ---------- audio ----------
    sr = 44100; a = np.zeros(int(sr*OUT/FPS)+sr*3, np.float32)
    def loadw(nm):
        try:
            w_ = wave.open(os.path.join(K['SOUND_DIR'], nm)); n = w_.getnframes(); ch = w_.getnchannels(); sw = w_.getsampwidth(); fr_ = w_.getframerate(); raw = w_.readframes(n)
            if sw == 1: x = (np.frombuffer(raw, np.uint8).astype(np.float32)-128)/128
            elif sw == 2: x = np.frombuffer(raw, np.int16).astype(np.float32)/32768
            elif sw == 4: x = np.frombuffer(raw, np.int32).astype(np.float32)/2147483648
            else: return None
            if ch > 1: x = x.reshape(-1, ch).mean(1)
            if fr_ != sr: x = np.interp(np.arange(int(len(x)*sr/fr_)), np.arange(len(x))*sr/fr_, x).astype(np.float32)
            return x
        except Exception: return None
    def addw(f, x, vol, maxlen=1.2):
        i = int(f/FPS*sr)
        if x is None: return False
        x = x[:int(maxlen*sr)]; e_ = min(len(x), len(a)-i)
        if e_ > 0: a[i:i+e_] += x[:e_]*vol
        return True
    def tone(f, f0, f1, dur, vol, decay=8, square=False):
        n = int(sr*dur); x = np.arange(n)/sr; wv = np.sin(2*np.pi*np.cumsum(np.linspace(f0, f1, n))/sr)
        if square: wv = np.sign(wv)*.5+wv*.5
        i = int(f/FPS*sr)
        if i+n > len(a): return
        a[i:i+n] += (wv*np.exp(-x*decay)*np.minimum(1, x*400)*np.minimum(1, (dur-x)*200)*vol).astype(np.float32)
    punch = loadw('duel_punch.wav'); oof = loadw('duel_oof.wav'); kick = loadw('duel_kick.wav'); sw_ = loadw('duel_swoosh.wav'); ko = loadw('duel_ko.wav'); chime = loadw('duel_chime.wav'); rn = np.random.RandomState(2)
    for f, kind, vol in sorted(sound_ev):
        if f < 1 or f > OUT: continue
        if kind == 'hit':
            if not addw(f, punch, .7*vol, .5): tone(f, 300, 110, .2, .4*vol, 14)
            tone(f, 180, 60, .25, .35*vol, 9)
        elif kind == 'ko':
            addw(f-6, sw_, .4, .6); addw(f, oof, .7, .9); addw(f+4, ko, .3, .8); tone(f+8, 900, 200, .9, .15, 3)
        elif kind == 'boing': tone(f, 260, 760, .2, .25*vol, 6)
        elif kind == 'crumble':
            n = int(sr*.45); nz = rn.randn(n).astype(np.float32); nz = np.convolve(nz, np.ones(90)/90, 'same'); i = int(f/FPS*sr); e_ = min(n, len(a)-i)
            if e_ > 0: a[i:i+e_] += nz[:e_]*np.exp(-np.arange(e_)/sr*7)*.7*vol
        elif kind == 'win':
            if chime is not None: addw(f, chime, .5, 1.5)
            for k_, n_ in enumerate([523, 659, 784, 1047, 784, 1047, 1319]): tone(f+k_*5, n_, n_, .55 if k_ == 6 else .2, .22, 3 if k_ == 6 else 9, True)
    a = a[:int(sr*OUT/FPS)]; a = a*min(1.0, .6/float(np.abs(a).max()))
    path = os.path.join(K['SOUND_DIR'], 'castle_brawl.wav')
    with wave.open(path, 'wb') as wv: wv.setnchannels(1); wv.setsampwidth(2); wv.setframerate(sr); wv.writeframes((a*32767).astype(np.int16).tobytes())
    se = sc.sequence_editor_create(); se.strips.new_sound('snd', path, 1, 1); K['pack_sounds']()
    r.image_settings.media_type = 'VIDEO'; r.image_settings.file_format = 'FFMPEG'; r.ffmpeg.format = 'MPEG4'; r.ffmpeg.codec = 'H264'; r.ffmpeg.constant_rate_factor = 'HIGH'; r.ffmpeg.audio_codec = 'AAC'
    r.filepath = r'C:\Users\marti\Videos\castle_brawl_'
    return {'objects': len(sc.collection.all_objects), 'OUT': OUT, 'sec': OUT/30, 'win': win, 'events': [(e['v'], e['a'], e['b']) for e in evs], 'exits': sorted(ex.items(), key=lambda kv: kv[1]), 'wo': o_of(wf), 'bumps': len(sim['bumps']), 'tiles': len(tiles)}
result = build()
