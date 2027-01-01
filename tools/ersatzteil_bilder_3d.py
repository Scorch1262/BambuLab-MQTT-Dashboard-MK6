# Rendert die Ersatzteil-Bilder des Dashboards (3D-Modelle, Blender/Cycles).
# Aufruf: pip install bpy   ->   python ersatzteil_bilder_3d.py 480 56 [name ...]
# Ergebnis: PNG in tools/teilebilder/; als WebP (Qualitaet 82) base64-kodiert in drucker_dashboard/resources/spare_images.json.
# Wird zum Betrieb des Dashboards NICHT benoetigt.
import bpy, math, sys, os, random
from mathutils import Vector, Matrix
R=math.radians
random.seed(3)
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'teilebilder'); os.makedirs(OUT,exist_ok=True)

# ---------- Szene ----------
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    M.clear()
M={}
def mat(name,col,rough=.5,metal=0,**k):
    key=(name,)
    if key in M: return M[key]
    m=bpy.data.materials.new(name)
    try: m.use_nodes=True
    except Exception: pass
    nt=m.node_tree; b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    for a,v in k.items():
        if a in('noise','speck','brushed'): continue
        b.inputs[a].default_value=v
    if 'noise' in k:       # feine Oberflaechenstruktur (Spritzguss, Pulverbeschichtung)
        sc,st=k['noise']; n=nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=sc; n.inputs['Detail'].default_value=4
        tc=nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'],n.inputs['Vector'])
        bp=nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=st; bp.inputs['Distance'].default_value=.02
        nt.links.new(n.outputs[0],bp.inputs['Height']); nt.links.new(bp.outputs[0],b.inputs['Normal'])
        if 'speck' in k:
            r=nt.nodes.new('ShaderNodeValToRGB'); c2=k['speck']; r.color_ramp.elements[0].position=.38; r.color_ramp.elements[1].position=.62
            r.color_ramp.elements[0].color=(*col,1); r.color_ramp.elements[1].color=(*c2,1)
            nt.links.new(n.outputs[0],r.inputs[0]); nt.links.new(r.outputs[0],b.inputs['Base Color'])
    if 'brushed' in k:
        tc=nt.nodes.new('ShaderNodeTexCoord'); mp=nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=k['brushed']
        n=nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=6; n.inputs['Detail'].default_value=5
        nt.links.new(tc.outputs['Object'],mp.inputs[0]); nt.links.new(mp.outputs[0],n.inputs['Vector'])
        r=nt.nodes.new('ShaderNodeMapRange'); r.inputs['To Min'].default_value=max(.05,rough-.12); r.inputs['To Max'].default_value=rough+.16
        nt.links.new(n.outputs[0],r.inputs[0]); nt.links.new(r.outputs[0],b.inputs['Roughness'])
        bp=nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=.08; bp.inputs['Distance'].default_value=.01
        nt.links.new(n.outputs[0],bp.inputs['Height']); nt.links.new(bp.outputs[0],b.inputs['Normal'])
    M[key]=m; return m
alu   =lambda: mat('alu',(.80,.81,.83),.30,1,brushed=(1,1,30))
steel =lambda: mat('steel',(.62,.63,.65),.22,1,brushed=(30,1,1))
dsteel=lambda: mat('dsteel',(.13,.135,.15),.32,1)
brass =lambda: mat('brass',(.83,.58,.22),.22,1)
copper=lambda: mat('copper',(.86,.42,.25),.25,1)
black =lambda: mat('black',(.018,.019,.021),.48,0,noise=(90,.25))
black2=lambda: mat('black2',(.045,.047,.052),.42,0,noise=(90,.2))
gloss =lambda: mat('gloss',(.012,.013,.016),.08,0)
grey  =lambda: mat('grey',(.28,.29,.31),.45,0,noise=(80,.2))
white =lambda: mat('white',(.82,.82,.80),.40,0)
rubber=lambda: mat('rubber',(.022,.022,.024),.75,0,noise=(60,.3))
sili  =lambda: mat('sili',(.03,.03,.033),.6,0,noise=(40,.15))
ptfe  =lambda: mat('ptfe',(.90,.92,.95),.22,0,**{'Transmission Weight':.25})
red   =lambda: mat('red',(.62,.03,.025),.38)
yellow=lambda: mat('yellow',(.85,.55,.03),.4)
blue  =lambda: mat('blue',(.03,.14,.5),.4)
green =lambda: mat('green',(.02,.45,.09),.4)
orange=lambda: mat('orange',(.9,.25,.02),.4)
pcb   =lambda: mat('pcb',(.006,.075,.032),.28,0,**{'Coat Weight':.5})
pcbk  =lambda: mat('pcbk',(.012,.014,.016),.28,0,**{'Coat Weight':.5})
gold  =lambda: mat('gold',(.95,.68,.25),.2,1)
glass =lambda: mat('glass',(.93,.98,.97),.02,0,**{'Transmission Weight':1.0,'IOR':1.45})
ceram =lambda: mat('ceram',(.86,.85,.82),.5)
card  =lambda: mat('card',(.47,.30,.16),.85,0,noise=(50,.3))
tape  =lambda: mat('tape',(.62,.50,.34),.25)
def emis(n,col,s):
    m=mat(n,col,.4); b=next(x for x in m.node_tree.nodes if x.type=='BSDF_PRINCIPLED')
    b.inputs['Emission Color'].default_value=(*col,1); b.inputs['Emission Strength'].default_value=s; return m

# ---------- Koerper ----------
def fin(o,m,bev=0,seg=3,smooth=True):
    if m: o.data.materials.clear(); o.data.materials.append(m)
    if bev:
        b=o.modifiers.new('b','BEVEL'); b.width=bev; b.segments=seg; b.limit_method='ANGLE'; b.angle_limit=R(35); b.use_clamp_overlap=True
    if smooth and hasattr(o.data,'polygons'):
        for p in o.data.polygons: p.use_smooth=True
        wn=o.modifiers.new('w','WEIGHTED_NORMAL') if bev else None
        if not bev:
            e=o.modifiers.new('e','EDGE_SPLIT'); e.split_angle=R(35)
    return o
def link(o): bpy.context.scene.collection.objects.link(o); return o
def mesh(vs,fs,m,bev=0,seg=3):
    me=bpy.data.meshes.new('m'); me.from_pydata(vs,[],fs); me.update(); return fin(link(bpy.data.objects.new('o',me)),m,bev,seg)
def box(x,y,z,sx,sy,sz,m,bev=.03,seg=3,rot=None):
    a,b,c=sx/2,sy/2,sz/2
    o=mesh([(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),(-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)],[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m,min(bev,min(sx,sy,sz)*.49),seg)
    o.location=(x,y,z)
    if rot: o.rotation_euler=[R(v) for v in rot]
    return o
def prism(pts,h,m,bev=.02,loc=(0,0,0),rot=None,seg=2):
    n=len(pts); v=[(x,y,0) for x,y in pts]+[(x,y,h) for x,y in pts]
    f=[tuple(reversed(range(n))),tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    o=mesh(v,f,m,bev,seg); o.location=loc
    if rot: o.rotation_euler=[R(a) for a in rot]
    return o
def rrect(w,h,r,n=8):
    p=[]
    for cx,cy,a0 in((w/2-r,h/2-r,0),(-w/2+r,h/2-r,90),(-w/2+r,-h/2+r,180),(w/2-r,-h/2+r,270)):
        for i in range(n+1):
            a=R(a0+90*i/n); p.append((cx+r*math.cos(a),cy+r*math.sin(a)))
    return p
def rbox(x,y,z,w,d,h,r,m,bev=.03,rot=None): return prism(rrect(w,d,r),h,m,bev,(x,y,z),rot)
AX={'z':(0,0,0),'x':(0,90,0),'y':(-90,0,0)}
def lathe(prof,m,loc=(0,0,0),ax='z',n=64,rot=None,bev=0):
    v=[];f=[];k=len(prof)
    for i in range(n):
        a=2*math.pi*i/n
        for r,z in prof: v.append((r*math.cos(a),r*math.sin(a),z))
    for i in range(n):
        j=(i+1)%n
        for q in range(k-1): f.append((i*k+q,j*k+q,j*k+q+1,i*k+q+1))
    o=mesh(v,f,m,bev); 
    import bmesh
    bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(o.data); bm.free()
    for p in o.data.polygons: p.use_smooth=True
    o.location=loc; o.rotation_euler=[R(a) for a in (rot or AX[ax])]; return o
def cyl(x,y,z,r,h,m,ax='z',bev=.02,n=64,rot=None):   # z = Unterkante entlang der Achse
    b=min(bev,r*.45,h*.45); c=b*.3
    return lathe([(0,0),(r-b,0),(r-c,c),(r,b),(r,h-b),(r-c,h-c),(r-b,h),(0,h)],m,(x,y,z),ax,n,rot)
def ring(x,y,z,r1,r2,h,m,ax='z',n=64,b=.015,rot=None):
    return lathe([(r1,b),(r1+b,0),(r2-b,0),(r2,b),(r2,h-b),(r2-b,h),(r1+b,h),(r1,h-b),(r1,b)],m,(x,y,z),ax,n,rot)
def tube(pts,r,m,cyc=False):
    c=bpy.data.curves.new('c','CURVE'); c.dimensions='3D'; c.bevel_depth=r; c.bevel_resolution=6; c.resolution_u=24; c.use_fill_caps=True
    s=c.splines.new('BEZIER'); s.bezier_points.add(len(pts)-1); s.use_cyclic_u=cyc
    for bp,p in zip(s.bezier_points,pts): bp.co=p; bp.handle_left_type=bp.handle_right_type='AUTO'
    c.materials.append(m); return link(bpy.data.objects.new('c',c))
def ribbon(pts,w,t,m):
    c=bpy.data.curves.new('c','CURVE'); c.dimensions='3D'; c.extrude=w/2; c.bevel_depth=t; c.resolution_u=24
    s=c.splines.new('BEZIER'); s.bezier_points.add(len(pts)-1)
    for bp,p in zip(s.bezier_points,pts): bp.co=p; bp.handle_left_type=bp.handle_right_type='AUTO'
    c.materials.append(m); return link(bpy.data.objects.new('c',c))
def gearpts(r,n,d=.13):
    p=[]
    for i in range(n):
        a=2*math.pi*i/n; s=2*math.pi/n
        for fr,rr in((0,r-d),(.16,r-d),(.30,r),(.52,r),(.66,r-d)): p.append((rr*math.cos(a+s*fr),rr*math.sin(a+s*fr)))
    return p
def cut(o,*tools):
    for t in tools:
        b=o.modifiers.new('bo','BOOLEAN'); b.operation='DIFFERENCE'; b.object=t; b.solver='EXACT'
        t.hide_render=True
        # Boolean vor Bevel
        o.modifiers.move(len(o.modifiers)-1,0)
    return o
def screw(x,y,z,r=.07,m=None,ax='z'):
    m=m or dsteel(); o=ring(x,y,z,r*.5,r,r*.9,m,ax,32,.008); i=cyl(x,y,z,r*.52,r*.35,gloss(),ax,.004,6); return o
def gear(x,y,z,r,n,h,m,bore=.2,ax='z',d=.13):
    o=prism(gearpts(r,n,d),h,m,.012,(x,y,z),AX[ax],1); 
    t=cyl(x,y,z-.2,bore,h+.4,m,ax,.001) if ax=='z' else cyl(x-.2,y,z,bore,h+.4,m,ax,.001) if ax=='x' else cyl(x,y-.2,z,bore,h+.4,m,ax,.001)
    cut(o,t); return o
def conn(x,y,z,m,pins=2,rot=None,s=1):   # JST-Stecker
    o=box(x,y,z,.18*pins*s+.12,.34*s,.26*s,m,.02,2,rot); return o
def wires(path,cols,sp=.07,r=.032,d=(1,0,0)):
    for i,c in enumerate(cols):
        k=(i-(len(cols)-1)/2)*sp; tube([(p[0]+d[0]*k,p[1]+d[1]*k,p[2]+d[2]*k+random.uniform(-.012,.012)*(0<j<len(path)-1)) for j,p in enumerate(path)],r,c)
def fan(x,y,z,s,h,ax='z',blades=9):     # Axialluefter, Achse z
    fr=rbox(x,y,z,s,s,h,s*.09,black(),.02); t=cyl(x,y,z-.1,s*.455,h+.2,black(),'z',.001); cut(fr,t)
    for a in(1,-1):
        for b in(1,-1):
            ho=cyl(x+a*s*.415,y+b*s*.415,z-.1,s*.045,h+.2,black(),'z',.001,24); cut(fr,ho)
    cyl(x,y,z+h*.15,s*.17,h*.75,black2(),'z',.03); ring(x,y,z+h*.9,0.001,s*.13,.006,grey())
    for i in range(blades):
        a0=2*math.pi*i/blades; v=[];f=[];N=10
        for q in range(N+1):
            rr=s*(.16+.275*q/N); sw=a0+.35*(q/N); wd=.36+.12*q/N; 
            for e in(0,1): 
                a=sw+wd*e; v.append((x+rr*math.cos(a),y+rr*math.sin(a),z+h*(.18+.62*e)))
        for q in range(N): f.append((2*q,2*q+1,2*q+3,2*q+2))
        o=mesh(v,f,black2()); so=o.modifiers.new('s','SOLIDIFY'); so.thickness=.03
    for i in range(3): 
        a=2*math.pi*i/3+.5; box(x+s*.31*math.cos(a),y+s*.31*math.sin(a),z+.04,s*.3,.05,.05,black(),.01,2,(0,0,math.degrees(a)))
def blower(x,y,z,s,h):                    # Radialluefter
    r=s*.46
    pts=[(r*math.cos(R(a)),r*math.sin(R(a))) for a in range(-90,181,8)]+[(-r,-s*.72),(-.02,-s*.72),(-.02,-r)]
    pts=[(r*math.cos(R(a)),r*math.sin(R(a))) for a in range(-80,181,6)]+[(-r,-s*.78),(s*.10,-s*.78),(s*.10,-r*.98)]
    o=prism(pts,h,black(),.03,(x,y,z)); t=cyl(x,y,z+h*.12,s*.30,h,black(),'z',.001); cut(o,t)
    mo=box(x-(r-s*.10)/2,y-s*.78,z+h/2,(r+s*.10)-.12,.3,h-.14,black(),.001); cut(o,mo)
    for i in range(30):
        a=2*math.pi*i/30; box(x+s*.255*math.cos(a),y+s*.255*math.sin(a),z+h*.5,s*.065,.02,h*.7,black2(),.004,1,(0,0,math.degrees(a)+35))
    ring(x,y,z+h*.80,s*.27,s*.288,.03,black2()); cyl(x,y,z+h*.12,s*.17,h*.78,black2(),'z',.04); ring(x,y,z+h*.905,.001,s*.12,.006,grey())
    for a in((-r*.85,r*.8),(r*.86,-r*.8)): ring(x+a[0],y+a[1],z,.05,.13,h,black())
def plate(m1,m2=None,pattern=None):
    w,d,t=3.6,3.4,.035
    P=rrect(w,d,.16); tab=lambda c:[(c-.5,-d/2+.01),(c-.42,-d/2-.24),(c+.42,-d/2-.24),(c+.5,-d/2+.01)]
    o=prism(P,t,m1,.008,(0,0,0),None,1)
    for c in(-1.05,1.05): prism(tab(c),t,m1,.008,(0,0,0),None,1)
    if m2:                                 # Rueckseite: aufgebogene Ecke -> zweite Platte daneben
        o2=prism(P,t,m2,.008,(.95,.75,-.25),None,1)
        for c in(-1.05,1.05): prism(tab(c),t,m2,.008,(.95,.75,-.25),None,1)
    return o
def pm(name,col,rough,metal,speck=None,sc=55,st=.35,**k):
    kk=dict(noise=(sc,st)); 
    if speck: kk['speck']=speck
    kk.update(k); return mat(name,col,rough,metal,**kk)

V={}   # name -> (func, Kamera-Azimut, Hoehe, Optionen)
def part(name,az=-32,el=30,**k):
    def d(f): V[name]=(f,az,el,k); return f
    return d
def group(f,loc,rot):
    h=bpy.data.objects.new('g',None); link(h); b=set(bpy.context.scene.objects); f()
    for o in set(bpy.context.scene.objects)-b: o.parent=h
    h.location=loc; h.rotation_euler=[R(a) for a in rot]; return h
# --- Druckplatten
PL=dict(az=-24,el=36)
@part('plate_textured',**PL)
def _(): plate(pm('pt',(.40,.235,.06),.40,.7,(.74,.47,.15),46,.6))
@part('plate_smooth',**PL)
def _(): plate(mat('ps',(.085,.075,.045),.16,.35,noise=(20,.03)))
@part('plate_dual',**PL)
def _(): plate(pm('pt',(.40,.235,.06),.40,.7,(.74,.47,.15),46,.6),mat('ps2',(.05,.05,.052),.18,.3))
@part('plate_cool',**PL)
def _(): plate(mat('pc',(.018,.05,.085),.33,.15,noise=(70,.2)))
@part('plate_eng',**PL)
def _(): plate(mat('pe',(.05,.052,.056),.38,.25,noise=(80,.25)))
@part('plate_effect',**PL)
def _():
    m=mat('px',(.03,.03,.034),.25,.5); nt=m.node_tree; b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED')
    ch=nt.nodes.new('ShaderNodeTexChecker'); ch.inputs['Scale'].default_value=14; ch.inputs['Color1'].default_value=(.02,.02,.025,1); ch.inputs['Color2'].default_value=(.20,.21,.24,1)
    tc=nt.nodes.new('ShaderNodeTexCoord'); mp=nt.nodes.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value=(0,0,R(45)); nt.links.new(tc.outputs['Object'],mp.inputs[0]); nt.links.new(mp.outputs[0],ch.inputs[0]); nt.links.new(ch.outputs[0],b.inputs['Base Color'])
    plate(m)
@part('glass',az=-24,el=34)
def _():
    fr=rbox(0,0,0,3.7,3.5,.10,.22,black(),.02); cut(fr,rbox(0,0,-.1,3.35,3.15,.4,.12,black(),.001))
    rbox(0,0,.03,3.4,3.2,.05,.12,mat('gl2',(.80,.93,.92),.02,0,**{'Transmission Weight':1.0,'IOR':1.3}),.008)
    for x in(-1.2,1.2): box(x,-1.68,.1,.5,.14,.08,black(),.02)
# --- Hotends
def finsink(z0=1.5,w=1.15,d=.95,n=8,dz=.17):
    box(0,0,z0+n*dz/2,w*.42,d*.6,n*dz,alu(),.02)
    for i in range(n): box(0,0,z0+i*dz+.05,w,d,.07,alu(),.012,2)
    cyl(0,0,z0+n*dz-.03,.24,.34,alu()); ring(0,0,z0+n*dz+.30,.09,.2,.04,dsteel())
def noz(tip,z=0,r=.36):
    lathe([(0,z),(.075,z),(.095,z+.02),(.26,z+.30),(r,z+.36),(r,z+.95),(r-.03,z+.98),(0,z+.98)],tip,(0,0,0))
    ring(0,0,z+.52,r-.01,r+.012,.03,dsteel()); ring(0,0,z+.70,r-.01,r+.012,.03,dsteel())
def nozzle(tip,flow=False):
    noz(tip); cyl(0,0,.95,.13,.6,steel()); finsink()
    if flow: ring(0,0,.60,.355,.40,.24,copper())
NZ=dict(az=-30,el=16)
@part('nozzle_ss',**NZ)
def _(): nozzle(steel())
@part('nozzle_hs',**NZ)
def _(): nozzle(mat('hs',(.10,.10,.115),.28,1))
@part('nozzle_hf',**NZ)
def _(): nozzle(mat('hs',(.10,.10,.115),.28,1),True)
@part('nozzle_wc',**NZ)
def _(): nozzle(mat('wc',(.30,.31,.34),.12,1))
@part('nozzle_wc_hf',**NZ)
def _(): nozzle(mat('wc',(.30,.31,.34),.12,1),True)
@part('nozzle_ind',**NZ)
def _():
    noz(mat('hs',(.10,.10,.115),.28,1)); cyl(0,0,.95,.13,.7,steel()); lathe([(.14,1.45),(.46,1.45),(.5,1.5),(.5,2.35),(.42,2.45),(.42,2.9),(.36,2.96),(.12,2.96),(.12,1.45)],alu())
    for z in(1.65,1.85,2.05,2.25): ring(0,0,z,.47,.53,.05,dsteel())
@part('hotend',az=-34,el=18)
def _():
    noz(brass(),0,.24); box(0,0,.98,1.0,.8,.62,sili(),.1); cyl(0,0,1.2,.13,.5,steel()); finsink(1.55)
    wires([(.45,.1,1.05),(1.0,.2,1.0),(1.35,.0,.55),(1.25,-.5,.1)],[red(),red()],.09,.045); wires([(.45,-.15,.95),(.9,-.2,.8),(1.0,-.6,.3),(.75,-1.0,.08)],[white(),white()],.08,.03)
    conn(1.25,-.62,.13,white(),2,(0,0,10)); conn(.72,-1.15,.13,white(),2,(0,0,20))
# --- Heizer/Sensor
@part('heater',az=-30,el=30)
def _():
    box(0,0,.45,1.5,1.0,.9,alu(),.06); cut(box(0,0,.92,1.3,.8,.1,alu(),.03),cyl(-.35,0,.6,.2,1,alu(),'z',.001)); cyl(-.35,0,.80,.18,.12,dsteel())
    rbox(.32,0,.95,.55,.55,.05,.06,ceram(),.01); [screw(x,y,.95,.07) for x in(-.62,.62) for y in(-.38,.38)]
    wires([(.75,.2,.5),(1.5,.3,.45),(1.9,-.4,.2),(1.4,-1.3,.09)],[red(),red()],.12,.055); wires([(.75,-.2,.4),(1.2,-.3,.35),(1.3,-.9,.12),(.6,-1.4,.08)],[white(),white()],.09,.035)
    conn(1.3,-1.45,.14,white(),2,(0,0,25)); conn(.42,-1.45,.14,white(),2,(0,0,70))
@part('heater_ceramic',az=-30,el=38)
def _():
    for i,(x,y,a) in enumerate(((-.9,.6,12),(0,.1,-4),(.9,-.3,-16))):
        rbox(x,y,.05,.62,.62,.14,.05,ceram(),.02,(0,0,a)); ring(x,y,.18,.10,.15,.02,dsteel())
        dx=math.sin(R(-a)); wires([(x+.05,y-.3,.13),(x+.1,y-.8,.14),(x+.25,y-1.2,.1),(x+.1,y-1.6,.07)],[red(),red()],.1,.045)
        conn(x+.1,y-1.72,.13,white(),2)
@part('sensor',az=-30,el=38)
def _():
    rbox(0,.3,.1,1.7,1.1,.08,.08,pcb(),.01); box(-.35,.35,.26,.5,.5,.16,black(),.02); box(.45,.55,.24,.3,.2,.12,black2(),.02)
    for i in range(5): box(-.35-.2+.1*i,.07,.21,.04,.1,.03,steel(),.005,1)
    for i in range(4): box(.3+.12*i,.15,.2,.06,.1,.05,mat('smd',(.5,.35,.2),.4),.008,1)
    box(.75,.3,.28,.24,.6,.22,white(),.02)
    for x,y in((-.7,.72),(-.7,-.1)): ring(x,y,.175,.07,.12,.01,gold())
    wires([(.85,.3,.3),(1.4,.25,.3),(1.6,-.5,.12),(.9,-1.0,.08),(0,-1.1,.08)],[red(),black2(),white()],.08,.036,(0,1,0)); conn(-.15,-1.1,.13,white(),3,(0,0,90))
@part('sock',az=-32,el=34)
def _():
    sm=mat('sili2',(.05,.05,.055),.42,0,noise=(30,.1),**{'Coat Weight':.15})
    def one():
        o=rbox(0,0,0,1.7,1.3,.95,.3,sm,.14); cut(o,rbox(0,0,-.1,1.42,1.02,.9,.2,sm,.001),cyl(0,0,.5,.24,1,sm,'z',.001),box(0,-.7,.2,.6,.5,.5,sm,.001))
        lathe([(.24,.9),(.44,.9),(.40,1.0),(.34,1.12),(.30,1.14),(.24,1.12),(.24,.9)],sm)
        box(.95,0,.5,.34,.42,.12,sm,.05)
    group(one,(-.55,.35,0),(0,0,8)); group(one,(1.2,-.35,.98),(-122,0,24))
# --- Schlauch / Fitting
@part('tube',az=-20,el=50,bg=(.30,.315,.33))
def _():
    pts=[]
    for i in range(0,37): 
        a=i*30; r=1.15+.012*i+random.uniform(-.02,.02); pts.append((r*math.cos(R(a)),r*math.sin(R(a)),.1+.035*(i%7)+.02*(i//7)))
    pts=[(2.0,-1.5,.1),(1.6,-.8,.1)]+pts+[(-.6,-1.7,.1),(-1.7,-1.9,.1)]
    tube(pts,.085,ptfe()); 
@part('fitting',az=-35,el=28)
def _():
    cyl(-.75,0,.45,.36,1.5,black(),'x',.06); 
    for i in range(12): a=2*math.pi*i/12; box(-.0,.36*math.cos(a),.45+.36*math.sin(a),.9,.06,.06,black(),.02,2,(math.degrees(a),0,0))
    for x,s in((-.95,1),(.75,1)): cyl(x,0,.45,.27,.2,steel(),'x',.03)
    ring(-1.12,0,.45,.12,.33,.12,blue(),'x'); ring(1.0,0,.45,.12,.33,.12,blue(),'x')
    tube([(-2.2,.1,.35),(-1.6,.02,.44),(-.9,0,.45)],.11,ptfe()); tube([(1.0,0,.45),(1.6,.02,.44),(2.2,.12,.35)],.11,ptfe())
@part('fitting4',az=-48,el=38)
def _():
    box(0,0,.43,1.5,2.0,.62,black(),.16)
    for y in(-.72,-.24,.24,.72):
        cyl(-1.0,y,.43,.17,.3,black2(),'x',.03); ring(-1.08,y,.43,.085,.215,.09,blue(),'x')
        tube([(-2.35,y*1.55,.34),(-1.75,y*1.15,.43),(-1.02,y,.43)],.085,ptfe())
    cyl(.72,0,.43,.21,.34,black2(),'x',.03); ring(1.04,0,.43,.09,.26,.1,blue(),'x')
    tube([(1.05,0,.43),(1.7,.03,.42),(2.35,.14,.34)],.095,ptfe())
    for y in(-.82,.82): screw(.45,y,.74,.08)
@part('pulley',az=-30,el=36)
def _():
    for x,y,s in((-.6,.25,1.0),(.95,-.55,.66)):
        cyl(x,y,.0,.78*s,.1*s,steel(),'z',.025); cyl(x,y,.1*s,.55*s,.52*s,dsteel(),'z',.01); cyl(x,y,.62*s,.78*s,.1*s,steel(),'z',.025)
        ring(x,y,.72*s,.14*s,.33*s,.09*s,steel()); ring(x,y,.81*s,.14*s,.2*s,.03*s,black2())
# --- Extruder/Mechanik
@part('extruder',az=-28,el=20)
def _():
    o=box(0,0,1.2,1.7,.8,2.2,black(),.12); cut(o,cyl(-.1,-.9,1.25,.60,.62,black(),'y',.001))
    gear(-.30,-.42,1.42,.28,18,.22,steel(),.08,'y',.05); gear(.10,-.42,1.07,.29,18,.22,brass(),.08,'y',.05)
    cyl(-.30,-.5,1.42,.08,.3,dsteel(),'y'); cyl(.10,-.5,1.07,.08,.3,dsteel(),'y')
    ring(-.1,-.44,1.25,.60,.68,.06,black2(),'y')
    [screw(x,-.45,z,.085,None,'y') for x in(-.7,.7) for z in(.25,2.15)]
    cyl(0,.4,1.45,.62,.5,dsteel(),'y',.05); cyl(0,0,2.25,.2,.25,black2()); ring(0,0,2.48,.1,.19,.06,blue()); cyl(0,0,-.08,.15,.25,steel())
    box(.98,-.05,1.25,.26,.4,1.0,grey(),.06)
@part('gear',az=-25,el=42)
def _():
    gear(-.55,.2,0,1.0,34,.42,steel(),.2,'z',.09); ring(-.55,.2,.42,.2,.42,.12,steel()); 
    gear(.98,-.35,0,.62,20,.42,steel(),.13,'z',.09); ring(.98,-.35,.42,.13,.28,.35,steel()); lathe([(.28,.0),(.28,.06),(.23,.12),(.28,.18),(.28,.24)],steel(),(.98,-.35,.55))
    ring(.15,-1.25,0,.14,.17,.18,steel()); ring(.15,-1.25,0,.30,.36,.18,steel()); ring(.15,-1.25,.03,.17,.30,.12,dsteel())
@part('motor',az=-35,el=24)
def _():
    rbox(0,0,0,1.7,1.7,.35,.14,alu(),.03); rbox(0,0,.35,1.68,1.68,.85,.22,black(),.02); rbox(0,0,1.2,1.7,1.7,.35,.14,alu(),.03)
    cyl(0,0,1.55,.44,.08,alu()); cyl(0,0,1.6,.12,.75,steel()); gear(0,0,1.85,.26,16,.4,brass(),.11,'z',.05); [screw(x,y,1.545,.09) for x in(-.62,.62) for y in(-.62,.62)]
    box(.1,-.92,.2,.6,.2,.26,white(),.02); wires([(.1,-1.0,.2),(.15,-1.4,.15),(.6,-1.6,.06),(1.5,-1.35,.06)],[red(),blue(),green(),black2()],.09,.036,(0,1,0))
# --- Schneider
@part('cutter_blade',az=-20,el=48)
def _():
    for x,y,a in((-.75,.35,8),(.1,-.05,-3),(.95,-.4,-14)):
        c,s=math.cos(R(a)),math.sin(R(a))
        prism([(-.3,-.75),(.3,-.45),(.3,.35),(-.3,.35)],.05,steel(),.006,(x,y,.06),(0,0,a),1)
        prism([(-.3,-.75),(.3,-.45),(.3,-.34),(-.3,-.64)],.02,mat('edge',(.95,.95,.97),.08,1),.002,(x,y,.10),(0,0,a),1)
        rbox(x-s*.55,y+c*.55,.02,.72,.55,.2,.08,black(),.03,(0,0,a)); ring(x-s*.6,y+c*.6,.2,.06,.12,.03,steel())
@part('cutter',az=-28,el=34)
def _():
    P=[(-1.6,-.25),(-.4,-.38),(.5,-.38),(1.5,.35),(1.5,.75),(1.15,.8),(.3,.25),(-.5,.2),(-1.6,.22)]
    o=prism(P,.42,black(),.06); cut(o,cyl(.1,-.07,-.2,.13,1,black(),'z',.001)); ring(.1,-.07,.0,.12,.24,.5,steel()); cyl(-1.35,-.02,.4,.12,.12,steel())
    prism([(1.35,.3),(2.0,.55),(2.05,.72),(1.35,.72)],.05,steel(),.005,(0,0,.18),None,1)
    lathe([(.0,0),(.17,0),(.17,.05),(0,.05)],steel(),(-.6,-1.0,.0)); tube([(-.9+.055*i/3,-1.0+.13*math.cos(i*1.05),.15+.13*math.sin(i*1.05)) for i in range(0,60)],.022,steel())
@part('toolhead',az=-28,el=14)
def _():
    o=box(0,0,1.35,1.9,1.1,2.1,black(),.22,6); cut(o,cyl(0,-.95,1.12,.60,.62,black(),'y',.001))
    group(lambda:fan(0,0,0,1.16,.2),(0,-.36,1.12),(90,0,0)); ring(0,-.575,1.12,.58,.66,.05,black2(),'y')
    box(0,-.555,2.05,1.25,.05,.36,gloss(),.02); box(-.35,-.583,2.05,.32,.01,.05,emis('el',(.6,.9,1),3),.003)
    lathe([(0,-.42),(.05,-.42),(.06,-.40),(.17,-.22),(.17,.1),(0,.1)],brass(),(0,0,.15)); box(0,0,.27,.62,.55,.26,sili(),.07)
    for sx in(-1,1): prism([(-.10,0),(.10,0),(.16,.45),(-.16,.45)],.5,black2(),.03,(sx*.52,.25,-.02),(90,0,0))
    box(0,.2,2.45,.8,.5,.14,grey(),.04); cyl(.0,.2,2.5,.12,.2,black2()); ring(0,.2,2.69,.06,.12,.05,blue())
@part('housing',az=-34,el=26)
def _():
    o=rbox(0,0,0,2.4,1.7,1.5,.2,black(),.05); cut(o,rbox(0,0,.14,2.15,1.45,2,.12,black(),.001),box(-.2,-.9,.75,1.2,.6,.6,black(),.001),*[box(.75,-.9,.35+.16*i,.5,.6,.07,black(),.001) for i in range(6)])
    for x in(-.92,.92):
        for y in(-.58,.58): ring(x,y,.1,.06,.13,1.2,black())
# --- Kabel
@part('cable',az=-20,el=44)
def _():
    P=[(-1.7,.9,.1),(-.6,1.05,.1),(.8,.75,.12),(1.3,0,.16),(.5,-.45,.2),(-.6,-.1,.24),(-1.2,-.6,.16),(-.4,-1.15,.1),(1.5,-1.0,.1)]
    tube(P,.10,black()); 
    for sx,p in((-1,P[0]),(1,P[-1])): 
        box(p[0]+sx*.16,p[1],.16,.34,.62,.28,white(),.03)
        for i in range(4): box(p[0]+sx*.335,p[1]-.21+.14*i,.16,.02,.07,.1,gold(),.004,1)
    for i in(1,5): pass
@part('cable_usb',az=-20,el=44)
def _():
    P=[(-1.5,.9,.14),(-.5,1.0,.12),(.9,.7,.12),(1.2,-.1,.16),(.2,-.35,.22),(-.9,-.1,.2),(-1.1,-.8,.14),(0,-1.1,.14),(1.0,-1.0,.14)]
    tube(P,.085,black())
    for sx,p in((-1,P[0]),(1,P[-1])):
        box(p[0]+sx*.3,p[1],.16,.62,.42,.24,black(),.09,5); o=box(p[0]+sx*.75,p[1],.16,.36,.32,.13,steel(),.06,5); cut(o,box(p[0]+sx*.85,p[1],.16,.36,.25,.07,steel(),.001)); cyl(p[0]+(sx*-.12 if sx>0 else 0),p[1],.15,.11,.12,black(),'x')
@part('cable_fpc',az=-24,el=40,bg=(.36,.375,.39))
def _():
    o=ribbon([(-1.7,-.2,0),(-1.0,.4,0),(0,-.45,0),(1.0,.4,0),(1.7,-.2,0)],.85,.012,mat('fpc',(.75,.74,.70),.35)); o.location=(0,0,.5)
    for x in(-1.7,1.7): 
        for i in range(8): box(x*1.0,-.235,.14+.1*i,.12,.012,.05,gold(),.003,1,(0,0,40 if x<0 else -40))
@part('antenna',az=-24,el=44)
def _():
    rbox(-.9,.4,.03,1.5,.5,.04,.06,mat('ant',(.02,.02,.022),.35),.008); box(-1.1,.45,.08,.7,.06,.01,gold(),.002,1); box(-.7,.33,.08,.3,.12,.01,gold(),.002,1)
    tube([(-.2,.4,.07),(.5,.5,.08),(1.2,.1,.08),(.7,-.7,.08),(-.4,-.8,.08)],.045,black()); cyl(-.5,-.8,.02,.11,.09,gold()); ring(-.5,-.8,.11,.05,.10,.03,gold())
def ic(x,y,w,d,z=.09,h=.12,pins=True):
    box(x,y,z+h/2+.01,w,d,h,black(),.012,2)
    if pins:
        for k in range(int(w/.09)):
            xx=x-w/2+.05+.09*k
            for s in(1,-1): box(xx,y+s*(d/2+.03),z+.02,.035,.08,.02,steel(),.004,1)
        for k in range(int(d/.09)):
            yy=y-d/2+.05+.09*k
            for s in(1,-1): box(x+s*(w/2+.03),yy,z+.02,.08,.035,.02,steel(),.004,1)
@part('board',az=-26,el=42)
def _():
    o=rbox(0,0,0,3.3,2.5,.08,.10,pcb(),.008); 
    for x in(-1.5,1.5):
        for y in(-1.1,1.1): ring(x,y,.078,.07,.13,.01,gold())
    ic(-.2,.25,.8,.8); ic(.95,.55,.5,.4); ic(-1.05,.6,.4,.35); ic(.9,-.05,.35,.35)
    for i in range(4): 
        x=-1.15+.62*i; o2=box(x,-1.02,.23,.5,.32,.3,white(),.02); cut(o2,box(x,-1.05,.33,.42,.22,.3,white(),.001)); [box(x-.15+.1*k,-1.02,.22,.03,.03,.2,gold(),.004,1) for k in range(4)]
    box(1.42,-.75,.27,.45,.5,.36,steel(),.02); box(1.45,.75,.24,.45,.5,.3,white(),.03)
    for x,y in((-1.15,.05),(-1.35,-.35),(-.85,-.4)): cyl(x,y,.08,.14,.36,black2(),'z',.02); ring(x,y,.44,.001,.11,.006,alu())
    box(.35,-.45,.2,.34,.34,.24,mat('ind',(.12,.12,.125),.6),.05)
    for i in range(26):
        x,y=random.uniform(-1.3,1.25),random.uniform(-.7,1.1)
        if abs(x+.2)<.6 and abs(y-.25)<.6: continue
        box(x,y,.1,.09,.05,.05,random.choice([mat('smd',(.45,.33,.2),.4),black2(),mat('smd2',(.6,.6,.6),.4)]),.006,1,(0,0,random.choice([0,90])))
    for i in range(9): box(-1.0+.23*i,.98,.082,.12,.012,.003,white(),.001,1)
# --- Reinigung/Luefter
@part('wiper',az=-30,el=26)
def _():
    br=mat('brush',(.78,.50,.18),.32,.9); random.seed(8)
    for yy in(.95,0,-.95):
        o=box(0,yy,.17,2.4,.62,.34,black(),.07); [screw(x,yy,.32,.09,steel()) for x in(-1.02,1.02)]
        box(0,yy,.37,1.72,.40,.1,black2(),.03)
        for i in range(34):
            for j in range(4):
                x=-.80+.048*i+random.uniform(-.012,.012); y=yy-.13+.087*j; tube([(x,y,.40),(x+random.uniform(-.03,.03),y+random.uniform(-.03,.03),.86+random.uniform(-.02,.02))],.013,br)
@part('fan',az=-30,el=52)
def _():
    fan(0,0,0,2.4,.6); wires([(1.1,-.9,.12),(1.6,-1.2,.1),(1.5,-1.8,.06),(.6,-1.9,.06)],[red(),black2(),yellow()],.08,.036,(0,1,0)); conn(.4,-1.9,.13,white(),3,(0,0,90))
@part('fan_blower',az=-30,el=48)
def _():
    blower(0,.4,0,2.5,.75); wires([(1.0,.0,.12),(1.6,-.2,.1),(1.8,-.9,.06),(1.0,-1.4,.06)],[red(),black2(),yellow()],.08,.036,(0,1,0)); conn(.82,-1.4,.13,white(),3,(0,0,90))
@part('duct',az=-32,el=28)
def _():
    w0,d0,w1,d1=1.9,1.1,.9,.45
    def lo(m,z,k): 
        A=[(-w0/2+k,-d0/2+k,1.7),(w0/2-k,-d0/2+k,1.7),(w0/2-k,d0/2-k,1.7),(-w0/2+k,d0/2-k,1.7)]; B=[(-w1/2+k-.3,-d1/2+k-.35,.0),(w1/2-k-.3,-d1/2+k-.35,.0),(w1/2-k-.3,d1/2-k-.35,.0),(-w1/2+k-.3,d1/2-k-.35,.0)]
        return A,B
    A,B=lo(0,0,0); A2,B2=lo(0,0,.09); v=A+B+A2+B2; f=[]
    for i in range(4):
        j=(i+1)%4; f+=[(i,j,4+j,4+i),(8+j,8+i,12+i,12+j),(j,i,8+i,8+j),(4+i,4+j,12+j,12+i)]
    o=mesh([(a,b,c+.05) for a,b,c in v],[tuple(reversed(q)) for q in f],black(),.03)
    fr=rbox(0,0,1.7,2.2,1.4,.14,.12,black(),.02); cut(fr,box(0,0,1.8,1.72,.92,.6,black(),.001)); [screw(x,y,1.84,.08) for x in(-.98,.98) for y in(-.58,.58)]
# --- Antrieb
@part('belt',az=-26,el=36)
def _():
    m=rubber(); L,r,h=1.15,.62,.36; outer=[];N=26
    path=[(L*(1-2*i/20),r) for i in range(21)]+[(-L+r*math.cos(R(90+180*i/N)),r*math.sin(R(90+180*i/N))) for i in range(1,N)]+[(-L+2*L*i/20,-r) for i in range(21)]+[(L+r*math.cos(R(-90+180*i/N)),r*math.sin(R(-90+180*i/N))) for i in range(1,N)]
    def off(k):
        n=len(path);q=[]
        for i in range(n):
            a,b=path[i-1],path[(i+1)%n]; dx,dy=b[0]-a[0],b[1]-a[1]; l=math.hypot(dx,dy); q.append((path[i][0]-dy/l*k,path[i][1]+dx/l*k))
        return q
    P,Q=path,off(.07); n=len(P); v=[(x,y,.06) for x,y in P]+[(x,y,.06) for x,y in Q]+[(x,y,.06+h) for x,y in P]+[(x,y,.06+h) for x,y in Q]
    f=[]
    for i in range(n):
        j=(i+1)%n; f+=[(i,j,n+j,n+i),(2*n+j,2*n+i,3*n+i,3*n+j),(j,i,2*n+i,2*n+j),(n+i,n+j,3*n+j,3*n+i)]
    o=mesh(v,f,m)
    # Zaehne innen
    peri=0; pts=off(.10)
    for i in range(0,n,1):
        a,b=pts[i-1],pts[(i+1)%n]; ang=math.degrees(math.atan2(b[1]-a[1],b[0]-a[0])); box(pts[i][0],pts[i][1],.06+h/2,.055,.07,h,m,.015,2,(0,0,ang))
    for x in(-L,L): 
        gear(x,0,.0,r-.10,26,.48,alu(),.13,'z',.06); ring(x,0,.0,.13,r-.02,.05,alu()); 
    ring(-L,0,.47,.13,r-.02,.05,alu()); cyl(-L,0,0,.125,.9,steel())
@part('rod',az=-30,el=30)
def _():
    cf=mat('cf',(.022,.022,.025),.22,.2,noise=(30,.1))
    for y in(-.42,.42): cyl(-2.0,y,.5,.13,4.0,cf,'x',.02)
    for x in(-2.0,2.0): box(x,0,.5,.42,1.4,.62,black(),.08); [screw(x,y,.8,.08) for y in(-.42,.42)]
    box(.3,0,.52,.95,1.35,.72,grey(),.08); [ring(.3+s*.44,y,.5,.13,.22,.1,brass(),'x') for s in(-1,.8) for y in(-.42,.42)]; [screw(.3+a,b,.87,.08) for a in(-.3,.3) for b in(-.45,.45)]
@part('foot',az=-30,el=32)
def _():
    for x,y in((-.75,.35),(.75,-.35)):
        lathe([(.0,0),(.72,0),(.76,.05),(.74,.14),(.58,.42),(.55,.62),(.50,.67),(.22,.67),(.22,.5),(0,.5)],rubber(),(x,y,0)); 
        for k in(.2,.28,.36): ring(x,y,k,.55,.72-(k-.14)*.5,.025,rubber())
        ring(x,y,.5,.07,.2,.03,steel()); cyl(x,y,.52,.1,.1,dsteel(),'z',.01,6)
# --- Elektrik
@part('psu',az=-32,el=30)
def _():
    o=box(0,0,.55,3.0,1.9,1.05,alu(),.02,2); hx=[]
    for i in range(11):
        for j in range(6): 
            x=-.95+.22*i+(.11 if j%2 else 0); y=-.62+.2*j
            hx.append(cyl(x,y,.95,.075,.4,alu(),'z',.001,6))
    bpy.ops.object.select_all(action='DESELECT') if bpy.context.object else None
    j=joinall(hx); cut(o,j); box(.15,0,.98,2.6,1.6,.02,gloss(),.001)
    box(-1.62,0,.35,.3,1.6,.45,black(),.03)
    for i in range(6): box(-1.66,-.62+.25*i,.6,.24,.17,.06,steel(),.01,1); screw(-1.66,-.62+.25*i,.62,.065,steel())
    box(.4,-.96,.5,1.4,.01,.6,white(),.002,1); box(.1,-.968,.66,.6,.006,.08,black(),.001,1); [box(.35,-.968,.5-.08*i,1.1,.006,.025,grey(),.001,1) for i in range(4)]; prism([(-.12,0),(.12,0),(0,.2)],.006,yellow(),.001,(.95,-.965,.6),(90,0,0),1)
@part('socket',az=-28,el=22)
def _():
    o=rbox(0,0,0,2.2,1.6,.16,.18,black(),.03,(90,0,0)); o.location=(0,.0,.9)
    b=box(0,.35,.9,1.5,.7,1.1,black(),.06); 
    P=[(-.62,-.38),(.62,-.38),(.62,.18),(.40,.40),(-.40,.40),(-.62,.18)]
    t=prism(P,.8,black(),.001,(0,.45,.9),(90,0,0)); cut(o,t); cut(b,t)
    i=prism([(x*.62,y*.62) for x,y in P],.55,black2(),.03,(0,.45,.9),(90,0,0)); 
    for x,z in((-.24,-.02),(.24,-.02),(0,.14)): box(x,.02,.9+z-.04,.06,.45,.16,steel(),.01)
    [screw(x,-.17,.9,.12,steel(),'y') for x in(-.92,.92)]
    for x in(-.4,0,.4): box(x,.85,.9,.16,.4,.04,brass(),.01)
def screenmat():
    m=bpy.data.materials.new('ui'); m.use_nodes=True; nt=m.node_tree; b=next(n for n in nt.nodes if n.type=='BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value=(.01,.012,.016,1); b.inputs['Roughness'].default_value=.06; return m
@part('screen',az=-26,el=26)
def _():
    T=(62,0,0); hold=bpy.data.objects.new('h',None); link(hold); before=set(bpy.context.scene.objects)
    rbox(0,0,0,3.2,2.1,.24,.16,black(),.05); rbox(0,0,.235,3.05,1.95,.03,.10,screenmat(),.008)
    e=lambda n,c,s=1.1: emis(n,c,s)
    box(0,.0,.267,2.75,1.6,.002,e('bg',(.02,.035,.06),.5),.0005,1); z=.27
    box(-.55,.55,z,1.4,.24,.002,e('w1',(.12,.17,.24)),.0005,1); box(-1.0,.55,z+.002,.4,.05,.002,e('w',(.8,.85,.9)),.0005,1)
    box(-.55,.0,z,1.4,.62,.002,e('w1',(.12,.17,.24)),.0005,1); box(-.55,-.14,z+.002,1.15,.09,.002,e('w2',(.25,.3,.36)),.0005,1); box(-.8,-.14,z+.004,.65,.09,.002,e('g',(.05,.7,.2),1.6),.0005,1); box(-.8,.12,z+.002,.6,.07,.002,e('w',(.8,.85,.9)),.0005,1)
    for i in range(2):
        for k in range(3): box(.55+.52*i,.5-.5*k,z,.46,.42,.002,e('w1',(.12,.17,.24)),.0005,1); cyl(.55+.52*i,.5-.5*k,z,.1,.004,e('ic%d'%((i+k)%3),[(.9,.35,.05),(.1,.5,.9),(.8,.85,.9)][(i+k)%3]),'z',.0005,32)
    box(-.55,-.55,z,1.4,.3,.002,e('w1',(.12,.17,.24)),.0005,1)
    bpy.context.view_layer.update()
    for o in set(bpy.context.scene.objects)-before: o.parent=hold
    hold.rotation_euler=(R(58),0,0); hold.location=(0,0,1.05)
    ribbon([(.3,.5,0),(.4,1.0,0),(.2,1.5,0)],.5,.01,mat('fpc',(.7,.69,.65),.35)).location=(0,0,.28)
@part('camera',az=-30,el=22)
def _():
    box(0,0,.75,1.9,.8,1.2,black(),.16,6); cyl(0,-.62,.78,.46,.3,black2(),'y',.05); ring(0,-.66,.78,.30,.42,.1,dsteel(),'y')
    lathe([(0,-.06),(.12,-.05),(.22,-.02),(.30,.04),(.30,.1),(0,.1)],mat('lens',(.02,.015,.06),.02,0,**{'Coat Weight':1.0}),(0,-.60,.78),'y'); cyl(0,-.57,.78,.13,.02,gloss(),'y')
    cyl(.66,-.41,1.1,.05,.03,emis('ld',(.1,.9,.3),4),'y',.005); [screw(x,-.40,z,.07,None,'y') for x,z in((-.75,.35),(.75,.35),(-.75,1.18))]
    tube([(.6,.35,.5),(1.3,.4,.3),(1.6,-.3,.07),(.9,-1.0,.07)],.06,black()); conn(.75,-1.1,.13,white(),4,(0,0,40))
@part('led',az=-22,el=40,bg=(.36,.375,.39))
def _():
    rbox(0,.2,.02,3.6,.5,.06,.05,mat('ledp',(.8,.8,.79),.35),.008)
    for i in range(9): 
        x=-1.55+.39*i; box(x,.2,.12,.22,.22,.08,white(),.01,2); cyl(x,.2,.155,.075,.012,emis('phos',(1,.72,.25),1.6),'z',.002)
        box(x+.19,.2,.10,.09,.06,.04,black2(),.005,1)
    wires([(1.75,.2,.1),(2.1,.05,.1),(1.9,-.6,.06),(.9,-.8,.06)],[red(),black2()],.08,.04,(0,1,0)); conn(.72,-.8,.13,white(),2,(0,0,90))
@part('heatbed',az=-24,el=38)
def _():
    rbox(0,0,.0,3.5,3.3,.16,.14,alu(),.02); rbox(0,0,.16,3.4,3.2,.04,.12,mat('mag',(.03,.03,.033),.6,0,noise=(60,.2)),.008)
    [screw(x,y,.2,.09,steel()) for x in(-1.55,1.55) for y in(-1.45,1.45)]
    wires([(1.0,-1.6,.06),(1.2,-2.0,.05),(1.9,-2.1,.05),(2.3,-1.6,.05)],[red(),red(),black2(),white()],.11,.05,(.3,1,0)); box(.95,-1.62,.05,.7,.25,.14,white(),.02)
@part('door',az=-26,el=14)
def _():
    fr=rbox(0,0,0,2.3,2.9,.12,.18,black(),.02,(90,0,0)); fr.location=(0,.06,1.5); cut(fr,rbox(0,.3,1.5,2.0,2.6,.8,.10,black(),.001,(90,0,0)))
    g=rbox(0,.03,1.5,2.05,2.65,.05,.1,mat('gl3',(.72,.86,.90),.03,0,**{'Transmission Weight':.92,'IOR':1.2}),.005,(90,0,0))
    box(-.95,-.14,1.5,.12,.12,.8,alu(),.04); [box(-.95,-.07,1.5+s*.32,.09,.12,.09,alu(),.02) for s in(1,-1)]
    for z in(.55,2.45): box(1.18,-.02,z,.16,.22,.42,dsteel(),.03); cyl(1.25,-.05,z-.25,.05,.5,steel())
@part('spool',az=-30,el=22)
def _():
    rbox(0,0,0,.34,1.5,1.7,.1,black(),.04); cyl(.15,0,1.25,.42,1.7,black(),'x',.05); cyl(1.75,0,1.25,.55,.14,black(),'x',.04)
    for i in range(10): a=2*math.pi*i/10; box(.95,.42*math.cos(a),1.25+.42*math.sin(a),1.5,.05,.05,black2(),.015,2,(math.degrees(a),0,0))
    [screw(.17,y,z,.09,steel(),'x') for y,z in((-.5,.3),(.5,.3))]
def spoolf(x,y,z,col,r=.62,w=.42):
    for s in(-1,1): ring(x+s*w/2-.025,y,z,.16,r,.05,mat('sp',(.55,.56,.58),.35,0,**{'Transmission Weight':.3}),'x')
    lathe([(.2,-w/2+.03)]+[(r*.84+(.012 if i%2 else 0),-w/2+.03+(w-.06)*i/24) for i in range(25)]+[(.2,w/2-.03)],col,(x,y,z),'x')
@part('ams',az=-28,el=24)
def _():
    rbox(0,0,0,3.3,1.9,.75,.2,black(),.06); o=rbox(0,0,.7,3.2,1.8,.10,.18,black2(),.02)
    cols=[mat('f1',(.7,.06,.04),.35),mat('f2',(.05,.4,.12),.35),mat('f3',(.04,.18,.6),.35),mat('f4',(.85,.6,.05),.35)]
    for i,c in enumerate(cols): spoolf(-1.12+.75*i,.05,1.0,c)
    lid=[]; N=16; prof=[(.88*math.cos(R(180*i/N)),.80+.95*math.sin(R(180*i/N))) for i in range(N+1)]
    v=[(-1.58,y,z) for y,z in prof]+[(1.58,y,z) for y,z in prof]; f=[(i,i+1,N+2+i,N+1+i) for i in range(N)]+[tuple(range(N+1)),tuple(reversed(range(N+1,2*N+2)))]
    g=mat('lid',(.95,.97,.98),.03,0,**{'Transmission Weight':1.0,'IOR':1.02,'Coat Weight':1.0}); l=mesh(v,f,g)
    box(0,-.97,.38,2.6,.03,.3,gloss(),.01); [cyl(-1.12+.75*i,-.99,.38,.05,.02,emis('ld2',(.9,.95,1),3),'y',.004) for i in range(4)]
@part('ams_hub',az=-30,el=30)
def _():
    box(0,0,.45,2.2,1.3,.85,black(),.12,5); box(.1,0,.89,1.3,.7,.03,gloss(),.01)
    for i in range(4): cyl(-1.12-.18,-.42+.28*i,.45,.10,.25,black2(),'x'); ring(-1.36,-.42+.28*i,.45,.06,.12,.07,blue(),'x'); tube([(-2.1,-.5+.33*i,.38),(-1.7,-.45+.3*i,.44),(-1.3,-.42+.28*i,.45)],.055,ptfe())
    cyl(1.08,0,.45,.12,.25,black2(),'x'); ring(1.3,0,.45,.06,.14,.08,blue(),'x'); tube([(1.35,0,.45),(1.8,0,.44),(2.2,.1,.38)],.055,ptfe())
    box(.2,-.66,.35,.5,.06,.25,white(),.02); [screw(x,y,.875,.075) for x in(-.9,.9) for y in(-.48,.48)]
@part('filter',az=-32,el=28)
def _():
    fr=box(0,0,.75,2.7,.6,1.5,black(),.05); cut(fr,box(0,0,.75,2.4,1.2,1.2,black(),.001)); fm=mat('coal',(.13,.13,.135),.8,0,noise=(25,.8))
    v=[];f=[];n=36
    for i in range(n+1): x=-1.2+2.4*i/n; y=-.24 if i%2 else -.02; v+=[(x,y,.15),(x,y,1.35)]
    for i in range(n): f.append((2*i,2*i+2,2*i+3,2*i+1))
    o=mesh(v,f,fm); [box(x,-.27,.75,.04,.05,1.25,black(),.01,2) for x in(-.4,.4)]; box(0,-.02,1.56,.6,.3,.1,grey(),.03)
# --- Verbrauch
@part('glue',az=-28,el=14)
def _():
    lathe([(0,0),(.44,0),(.47,.03),(.47,.22),(.44,.25),(.44,1.85),(.42,1.9),(0,1.9)],white()); lathe([(.442,.42),(.446,.42),(.446,1.6),(.442,1.6)],blue()); lathe([(.447,.85),(.449,.85),(.449,1.2),(.447,1.2)],white())
    lathe([(0,1.9),(.33,1.9),(.33,2.12),(.30,2.2),(0,2.22)],mat('gl',(.93,.93,.9),.3,0,**{'Subsurface Weight':.3}))
    lathe([(0,0),(.44,0),(.46,.03),(.45,.75),(.41,.8),(0,.8)],blue(),(1.15,-.35,0)); [box(1.15+.455*math.cos(a),-.35+.455*math.sin(a),.4,.02,.03,.6,blue(),.006,1,(0,0,math.degrees(a))) for a in [2*math.pi*i/26 for i in range(26)]]
@part('glue_liquid',az=-28,el=14)
def _():
    lathe([(0,0),(.55,0),(.6,.05),(.6,1.5),(.52,1.72),(.27,1.85),(.27,2.0),(0,2.0)],mat('bot',(.85,.88,.9),.18,0,**{'Transmission Weight':.45,'Subsurface Weight':.2})); lathe([(.602,.3),(.606,.3),(.606,1.3),(.602,1.3)],blue()); lathe([(.607,.7),(.609,.7),(.609,1.0),(.607,1.0)],white())
    lathe([(0,1.95),(.32,1.95),(.32,2.3),(.24,2.4),(.1,2.75),(0,2.78)],black2())
@part('grease',az=-24,el=40)
def _():
    lathe([(0,0),(.30,0),(.30,.35),(.18,.42),(.08,.75),(0,.76)],white(),(-1.45,-.05,.45),None or 'x',64,(0,-90,0)) 
    v=[];f=[];n=40;k=14; L=2.6
    for i in range(k+1):
        t=i/k; w=.42+.18*t; h=.42*(1-t)**.75+.02
        for j in range(n): a=2*math.pi*j/n; v.append((-1.45+L*t,w*math.cos(a),max(.03,.45*(1-t)+.05*t)+h*math.sin(a)))
    for i in range(k):
        for j in range(n): f.append((i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j))
    f+= [tuple(range(n))]
    mesh(v,f,alu()); 
    s=[];g=[]
    for i in range(3,11):
        t=i/k; w=.424+.18*t; h=.424*(1-t)**.75+.024
        for j in range(4,17): a=2*math.pi*j/n; s.append((-1.45+L*t,w*math.cos(a),max(.03,.45*(1-t)+.05*t)+h*math.sin(a)))
    for i in range(7):
        for j in range(12): g.append((i*13+j,i*13+j+1,(i+1)*13+j+1,(i+1)*13+j))
    mesh(s,g,orange()); box(1.16,0,.06,.12,1.22,.1,alu(),.02)
@part('oil',az=-28,el=14)
def _():
    lathe([(0,0),(.5,0),(.55,.05),(.55,1.25),(.45,1.5),(.22,1.6),(.22,1.75),(0,1.75)],mat('oilb',(.95,.72,.25),.08,0,**{'Transmission Weight':.75,'IOR':1.4})); lathe([(.552,.25),(.556,.25),(.556,1.05),(.552,1.05)],white()); lathe([(.557,.75),(.559,.75),(.559,.9),(.557,.9)],black())
    cyl(0,0,1.7,.28,.28,black()); lathe([(0,1.95),(.14,1.95),(.10,2.2),(.035,2.95),(0,2.95)],steel())
@part('scraper',az=-24,el=40)
def _():
    o=rbox(-.9,0,.05,2.0,.62,.34,.28,black(),.1); rbox(-.95,0,.385,1.2,.26,.02,.12,grey(),.008); box(.25,0,.2,.5,.5,.2,black(),.05)
    prism([(.4,-.24),(.95,-.24),(1.5,-.78),(1.95,-.78),(1.95,.78),(1.5,.78),(.95,.24),(.4,.24)],.035,steel(),.006,(0,0,.18),None,1)
@part('kit',az=-32,el=28)
def _():
    box(0,0,.7,2.5,1.8,1.4,card(),.025); box(0,0,1.405,2.5,.34,.012,tape(),.003,1); box(1.253,0,1.2,.012,.34,.4,tape(),.003,1); box(-1.253,0,1.2,.012,.34,.4,tape(),.003,1)
    box(.55,-.905,.7,.95,.01,.6,white(),.002,1); [box(.2+.07*i,-.912,.62,.02+.02*(i%3==0),.004,.3,black(),.001,1) for i in range(11)]; box(.45,-.912,.88,.6,.004,.05,black(),.001,1)
@part('screws',az=-26,el=44)
def _():
    def sc(x,y,a,L,r=.13):
        h=bpy.data.objects.new('h',None); link(h); P=[(r*.97,0)]
        k=int(L/.05); pr=[]
        for i in range(k): pr+=[(r,.05*i),(r*.84,.05*i+.025)]
        A=[lathe([(0,0)]+pr+[(r,L),(0,L)],steel(),(0,0,0),'x',40)]
        A.append(ring(L,0,0,r*.85,r*1.75,r*1.7,dsteel(),'x',48)); A.append(cyl(L,0,0,r*.9,r*.7,gloss(),'x',.004,6))
        for q in A: q.parent=h
        h.location=(x,y,r*1.75); h.rotation_euler=(0,0,R(a))
    sc(-1.5,.7,12,1.4); sc(-1.3,-.1,-8,1.1); sc(-.4,-.95,24,1.3); sc(.7,.9,-28,.8,.1); sc(.9,-.3,50,.7,.1)
    for x,y in((.35,.35),(1.6,-.75)): lathe([(.13,0),(.27,0),(.27,.2),(.13,.2),(.13,0)],steel(),(x,y,0),'z',6)
    for x,y in((-.55,-.45+.95),(.15,1.35)): ring(x,y,0,.13,.28,.035,steel())
@part('laser',az=-32,el=18)
def _():
    box(0,0,1.45,1.3,1.1,1.5,black(),.08)
    for i in range(9): box(0,.0,.95+.14*i,1.42,1.22,.05,alu(),.01,2)
    lathe([(.18,0),(.36,.0),(.36,.35),(.42,.4),(.42,.72),(0,.72)],alu()); cyl(0,0,.05,.2,.08,mat('ln',(.02,.05,.3),.03,0,**{'Coat Weight':1.0}))
    fan(0,0,2.22,1.15,.24); box(.0,-.62,1.5,.7,.02,.4,yellow(),.004,1); prism([(-.12,0),(.12,0),(0,.2)],.006,black(),.001,(0,-.635,1.42),(90,0,0),1)
@part('goggles',az=-28,el=20)
def _():
    g=mat('gg',(.55,.10,.01),.05,0,**{'Transmission Weight':.8,'IOR':1.15}); N=30; v=[];f=[]
    def wrap(r,z0,z1,m,a0=-70,a1=70,t=.05,nose=False):
        v=[];f=[]
        for i in range(N+1):
            a=R(a0+(a1-a0)*i/N); x=r*math.sin(a); y=-r*.72*math.cos(a)+.6; lo=z0
            if nose: lo=z0+.42*math.exp(-(x/.22)**2)
            v+=[(x,y,lo),(x,y,z1)]
        for i in range(N): f.append((2*i,2*i+2,2*i+3,2*i+1))
        o=mesh(v,f,m); s=o.modifiers.new('s','SOLIDIFY'); s.thickness=t; return o
    wrap(1.45,.25,1.12,g,nose=True); wrap(1.48,1.08,1.28,black(),t=.12); wrap(1.47,.18,.28,black(),-70,-14,.09); wrap(1.47,.18,.28,black(),14,70,.09)
    for s in(-1,1): 
        tube([(s*1.36,.25,1.12),(s*1.42,1.0,1.12),(s*1.38,1.8,1.08),(s*1.3,2.3,.75)],.075,black()); box(s*1.36,.2,.75,.12,.34,.95,black(),.05)

def joinall(objs):
    vs=[];fs=[]
    for o in objs:
        mw=Matrix.Translation(o.location)@o.rotation_euler.to_matrix().to_4x4(); b=len(vs)
        vs+=[tuple(mw@v.co) for v in o.data.vertices]; fs+=[tuple(b+i for i in p.vertices) for p in o.data.polygons]
    for o in objs: bpy.data.objects.remove(o)
    me=bpy.data.meshes.new('j'); me.from_pydata(vs,[],fs); return link(bpy.data.objects.new('j',me))

# Werkzeugkopf: Luefter an die Vorderseite drehen
def toolhead_fix():
    pass

def render(name,res,spp):
    reset(); random.seed(5); f,az,el,opt=V[name]; f(); sc=bpy.context.scene; bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get(); pts=[]
    for o in sc.objects:
        if o.type in('MESH','CURVE') and not o.hide_render:
            e=o.evaluated_get(dg); me=e.to_mesh(); mw=o.matrix_world
            st=max(1,len(me.vertices)//400); pts+=[mw@v.co for v in list(me.vertices)[::st]]
    zmin=min(p.z for p in pts); 
    # Boden + Hohlkehle
    bgc=opt.get('bg',(.60,.615,.63)); wall=mat('floor',bgc,.7,0,**{'Emission Color':(*bgc,1),'Emission Strength':.42}); S=60; prof=[(-S,0),(8,0)]+[(8+6*math.sin(R(a)),6-6*math.cos(R(a))) for a in range(10,91,10)]+[(14,60)]
    A=R(az); fv=[];ff=[]
    for y,z in prof:
        for x in(-S,S): fv.append((x*math.cos(-A)*1+y*math.sin(-A),-x*math.sin(-A)+y*math.cos(-A),z+zmin-.002))
    for i in range(len(prof)-1): ff.append((2*i,2*i+1,2*i+3,2*i+2))
    fl=mesh(fv,ff,wall); fl.modifiers.clear()
    # Kamera
    d=Vector((math.sin(A)*math.cos(R(el)),-math.cos(A)*math.cos(R(el)),math.sin(R(el)))); cam=bpy.data.cameras.new('c'); cam.lens=85; cam.sensor_width=36; co=link(bpy.data.objects.new('c',cam)); sc.camera=co
    q=(d).to_track_quat('Z','Y'); rm=q.to_matrix(); r_,u_=rm@Vector((1,0,0)),rm@Vector((0,1,0))
    ctr=sum(pts,Vector())/len(pts); tanh=18/85
    for it in range(6):
        D=lambda p:0
        xs=[(p-ctr).dot(r_) for p in pts]; ys=[(p-ctr).dot(u_) for p in pts]; zs=[(p-ctr).dot(d) for p in pts]
        ctr=ctr+r_*((max(xs)+min(xs))/2)+u_*((max(ys)+min(ys))/2)
    dist=max(max(abs((p-ctr).dot(r_))/.90,abs((p-ctr).dot(u_))/.75/.86)/tanh+(p-ctr).dot(d) for p in pts)
    co.location=ctr+d*dist; co.rotation_euler=q.to_euler(); cam.clip_end=500
    rad=max((p-ctr).length for p in pts)
    def area(ang,h,size,pw,dd=3.2):
        a=A+R(ang); p=ctr+Vector((math.sin(a)*math.cos(R(h)),-math.cos(a)*math.cos(R(h)),math.sin(R(h))))*rad*dd
        L=bpy.data.lights.new('l','AREA'); L.size=size*rad; L.energy=pw*rad*rad; o=link(bpy.data.objects.new('l',L)); o.location=p; o.rotation_euler=(p-ctr).to_track_quat('Z','Y').to_euler()
    area(-55,48,1.8,190); area(75,28,2.4,55); area(165,48,1.8,150); area(0,85,2.0,40)
    w=bpy.data.worlds.new('w'); sc.world=w; 
    try: w.use_nodes=True
    except Exception: pass
    bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(.9,.95,1,1); bg.inputs[1].default_value=.28
    sc.render.engine='CYCLES'; c=sc.cycles; c.device='CPU'; c.samples=spp; c.use_denoising=True; c.max_bounces=8; c.transmission_bounces=8; c.use_adaptive_sampling=True
    try: c.denoiser='OPENIMAGEDENOISE'
    except Exception: pass
    sc.render.resolution_x=res; sc.render.resolution_y=res*3//4; sc.render.resolution_percentage=100; sc.view_settings.view_transform='Khronos PBR Neutral'
    sc.view_settings.exposure=opt.get('ex',-1.0); sc.render.image_settings.file_format='PNG'; sc.render.filepath=f'{OUT}/{name}.png'; bpy.ops.render.render(write_still=True)

if __name__=='__main__':
    res,spp=int(sys.argv[1]),int(sys.argv[2]); names=sys.argv[3:] or list(V)
    import time,traceback
    for n in names:
        t=time.time()
        try: render(n,res,spp); print('OK',n,round(time.time()-t,1),flush=True)
        except Exception: print('ERR',n,flush=True); traceback.print_exc()
