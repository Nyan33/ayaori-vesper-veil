# Blender 4.3 offline scene. One camera, no character or imported stills.
import bpy,math,sys,random,os
from mathutils import Vector,Matrix
from math import sin,cos,pi,radians
args=sys.argv[sys.argv.index('--')+1:]
full='full' in args
def out(path):return os.path.join(os.environ['WK'],path)
random.seed(811)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES';sc.cycles.device='CPU'
sc.cycles.samples=108 if full else 5
sc.cycles.max_bounces=6 if full else 3
sc.cycles.use_denoising=False
sc.cycles.use_adaptive_sampling=True
sc.cycles.adaptive_threshold=.024 if full else .18
sc.cycles.sample_clamp_indirect=3
sc.render.resolution_x=2080 if full else 1040
sc.render.resolution_y=796 if full else 398
sc.render.resolution_percentage=100
sc.world=bpy.data.worlds.new('After rain')
sc.world.use_nodes=True
sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.105,.145,.27,1)
sc.world.node_tree.nodes['Background'].inputs[1].default_value=.38
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.82
def linear(x):return ((x+.055)/1.055)**2.4 if x>.04045 else x/12.92
def color(h):return (*[linear(int(h[i:i+2],16)/255)for i in [0,2,4]],1)
def mat(name,h,metal=0.,rough=.35,coat=.0,light=0):
    m=bpy.data.materials.new(name);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    p.inputs['Base Color'].default_value=color(h)
    p.inputs['Metallic'].default_value=metal
    p.inputs['Roughness'].default_value=rough
    p.inputs['Coat Weight'].default_value=coat
    p.inputs['Coat Roughness'].default_value=.1
    if light:
        p.inputs['Emission Color'].default_value=color(h);p.inputs['Emission Strength'].default_value=light
    return m
def bump(m,scale,dist,strength=.34,stretch=(1,1,1)):
    tree=m.node_tree;n=tree.nodes; l=tree.links
    pos=n.new('ShaderNodeNewGeometry');tex=n.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=scale
    tex.inputs['Detail'].default_value=5
    k=n.new('ShaderNodeVectorMath');k.operation='MULTIPLY';k.inputs[1].default_value=stretch
    l.new(pos.outputs['Position'],k.inputs[0]);l.new(k.outputs[0],tex.inputs['Vector'])
    b=n.new('ShaderNodeBump');b.inputs['Strength'].default_value=strength;b.inputs['Distance'].default_value=dist
    l.new(tex.outputs['Fac'],b.inputs['Height']);l.new(b.outputs['Normal'],n['Principled BSDF'].inputs['Normal'])
def mesh(name,verts,faces,m):
    geo=bpy.data.meshes.new(name);geo.from_pydata(verts,[],faces);geo.update()
    o=bpy.data.objects.new(name,geo);sc.collection.objects.link(o)
    if m:geo.materials.append(m)
    return o
def finish(o,b):
    if b:
        mod=o.modifiers.new('Edge catches','BEVEL');mod.width=b;mod.segments=3;mod.harden_normals=True
        mod=o.modifiers.new('Normals','WEIGHTED_NORMAL')
    return o
def box(name,p,size,m,b=0,rot=0):
    a,d,h=[v/2 for v in size]
    v=[(x,y,z) for z in (-h,h)for x,y in [(-a,-d),(a,-d),(a,d),(-a,d)]]
    o=mesh(name,v,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
    o.location=p;o.rotation_euler.z=rot;return finish(o,b)
def tube(name,p,q,r,m,n=10,b=0,r2=None):
    a=Vector(p);d=Vector(q)-a;l=d.length
    v=[(math.cos(i*2*pi/n)*rr,sin(i*2*pi/n)*rr,z) for z,rr in ((-l/2,r),(l/2,r if r2 is None else r2)) for i in range(n)]
    f=[tuple(reversed(range(n))),tuple(range(n,n*2))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    o=mesh(name,v,f,m);o.location=a+d/2;o.rotation_mode='QUATERNION';o.rotation_quaternion=d.to_track_quat('Z','Y')
    for poly in o.data.polygons[2:]:poly.use_smooth=True
    return finish(o,b)
def curve(name,path,r,m,loop=False):
    data=bpy.data.curves.new(name,'CURVE');data.dimensions='3D';data.bevel_depth=r;data.bevel_resolution=2;data.resolution_u=1
    s=data.splines.new('POLY');s.points.add(len(path)-1)
    for pt,xyz in zip(s.points,path):pt.co=(*xyz,1)
    s.use_cyclic_u=loop;obj=bpy.data.objects.new(name,data);data.materials.append(m);sc.collection.objects.link(obj)
    return obj
def bez(a,b,c,d,steps=16):
    return [tuple((1-t)**3*x+3*t*(1-t)**2*y+3*t*t*(1-t)*z+t**3*w for x,y,z,w in zip(a,b,c,d))for t in [i/steps for i in range(1,steps+1)]]
def board(name,outline,z,h,m,b=.004,tilt=0,hinge=-.755):
    def loc(x,y,z0):return(hinge+(x-hinge)*cos(tilt)-z0*sin(tilt),y,z+z0*cos(tilt)+(x-hinge)*sin(tilt))
    v=[loc(x,y,t) for t in (0,h)for x,y in outline];n=len(outline)
    fs=[tuple(reversed(range(n))),tuple(range(n,n*2))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    o=mesh(name,v,fs,m)
    for f in o.data.polygons[2:]:f.use_smooth=True
    return finish(o,b)
def lamp(name,pos,target,rgb,power,w,h):
    data=bpy.data.lights.new(name,'AREA');data.shape='RECTANGLE';data.size=w;data.size_y=h
    data.energy=power;data.color=rgb
    o=bpy.data.objects.new(name,data);sc.collection.objects.link(o);o.location=pos;o.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    return o
# Vesper Veil • original tracery, gold butterfly reliquary, vaulted nave
# Use the Blender 4.3 Cycles renderer, not a runtime 3D surface.
iv=mat('Carrara','E0D3BA',.08,.34)
stone=mat('Old stone','80768A',.15,.42)
black=mat('Slate','292742',.24,.24,.25)
gold=mat('Vermeil','E7AD52',.83,.21,.24)
frieze=mat('Light brass','FFD797',.56,.19,.28,.13)
dark=mat('Rosewood','361E25',.20,.29)
silk=mat('Imperial velvet','3D2148',.04,.68)
ink=mat('Enamel','393362',.25,.25)
wick=mat('Candle flame','FFB85A',0.,.4,0.,15.)
g=[mat('Light passing through glass',h,.1,.25,.3,v)for h,v in [('B7DCEB',3.3),('749CDC',2.7),('5466B6',1.9),('CEBFFF',2.7),('FFF0CA',6.5),('FFC579',4.2),('8972B1',2.8),('58878C',3.6)]]
bump(iv,5,.018,.27);bump(black,3,.025,.18)
def ring(x,y,z,r,m,t=.028):
    curve('Rosette fillet',[(x+r*cos(a*pi/48),y,z+r*sin(a*pi/48)) for a in range(96)],t,m,True)
def post(x,y,z,r,h,m):
    tube('Pillar',(x,y,z),(x,y,z+h),r,m,20)
def arch(x,y,z,r,h,depth,m,side=False):
    for k in [-1,1]:
        a=(x+r*k,y,z);b=(x+1.00*r*k,y,z+h*.60);c=(x+.36*r*k,y,z+h*.79);d=(x,y,z+h)
        path=[a]+bez(a,b,c,d,20)
        if side:path=[(x,y+xx-x,zz) for xx,yy,zz in path]
        curve('Ogive',path,depth,m)
def rosette(x,y,z,r,count):
    def point(a,q):return(x+q*r*cos(a),y,z+q*r*sin(a))
    for j in range(count):
        a,b=[(j+p)*2*pi/count for p in (0,1)]
        for t,(r0,r1) in enumerate([(0,.17),(.17,.43),(.43,.73),(.73,.88),(.88,.98)]):
            c=.5*(a+b)
            A,B,C,D=point(a,r0),point(b,r0),point(b,r1),point(a,r1)
            M=point(c,(r0+r1)*.52)
            for i,(p,q) in enumerate([(A,B),(B,C),(C,D),(D,A)]):
                palette=[[4,5,4,0],[4,0,3,4],[1,0,6,0],[2,3,5,1],[4,2,4,1]]
                ix=palette[t][(i+j%2)%4]
                mesh('Cut glass',[p,q,M],[(0,1,2)],g[ix])
            curve('Leadlight',[D,M,C],r*.004,black)
        curve('Radial', [point(a,.09),point(a,.99)],r*.009,black)
        for t in (0,1):
            d=(a+b)*.5
            cx=x+r*.55*cos(d);cz=z+r*.55*sin(d)
            ring(cx,y-.04,cz,.27*r if t==0 else .30*r,gold if t else ink,r*.008)
    for radius,m,thick in [(1.07,iv,.044),(1.022,gold,.021),(.985,ink,.028),(.938,frieze,.009),(.86,gold,.015),(.74,ink,.019),(.43,gold,.012),(.17,frieze,.022),(.08,iv,.025)]:
        ring(x,y-.07,z,r*radius,m,r*thick)
def flame(x,y,h):
    post(x,y,h,.033,.24,iv)
    tube('Point of flame',(x,y,h+.24),(x,y,h+.35),.022,wick,8,r2=.001)
def candelabrum(x,y,h):
    post(x,y,0,.042,h,gold)
    for r,z,l in [(.22,.01,.04),(.10,.05,.14),(.078,h-.31,.045),(.10,h-.19,.06)]:
        post(x,y,z,r,l,gold)
    for a in range(6):
        X=x+.24*cos(pi*a/3);Y=y+.24*sin(pi*a/3)
        curve('Sconce',[(x,y,h-.22),(X,Y,h-.1),(X,Y,h)],.021,gold)
        post(X,Y,h,.058,.02,frieze);flame(X,Y,h)
    flame(x,y,h+.17)
def wing(x,y,z,r):
    # A stained-glass moth, four independently carved wings
    for sgn in [-1,1]:
        for u,w in [(1,1),(-1,.74)]:
            k=sgn*r*w;l=u*r
            a=(x,y,z);b=(x+k*.30,y,z+l*.68);c=(x+k*.65,y,z+l*.46);d=(x+k,y,z+l*.78)
            e=(x+k*.98,y,z-l*.19);f=(x+k*.49,y,z+l*.07)
            path=[a]+bez(a,b,c,d)+bez(d,e,f,a)
            curve('Gilt wing',path,.024*r,frieze)
            pts=[(x+(X-x)*.99,y+.04,z+(Z-z)*.99)for X,Y,Z in path[:-1]]
            v=mesh('Enamel wing',pts,[tuple(range(len(pts)))],g[6 if u>0 else 2])
            for t in (.33,.58,.82):
                curve('Vein',[a,(x+k*.42,y-.03,z+l*.23),(x+k*t,y-.02,z+l*(.46*t+.056))],.009*r,frieze)
        curve('Antenna',[(x,y,z),(x+sgn*.06*r,y,z+.27*r),(x+sgn*.24*r,y,z+.54*r)],r*.011,frieze)
    tube('Pearl',(x,y-.05,z-.30*r),(x,y-.05,z+.19*r),.08*r,frieze,16,.0,.028*r)
for j in range(-10,14):
    for i in range(-9,9):
        box('Paving',(i+.5,j+.5,-.05),(.995,.995,.10),black if (i+j)%2 else stone,.005)
box('Aisle',(0,-2,.013),(2.6,22,.022),silk)
for sign in [-1,1]:
    for x in (1.14,1.21):box('Embroidery',(sign*x,-2,.025),(.025,22,.015),frieze)
    for i in range(7):
        x=sign*3.25;y=-4.5+i*1.72
        box('Bench',(x,y,.54),(3.10,.51,.1),dark,.045)
        box('Pew',(x,y-.27,.87),(3.10,.085,.67),dark,.026)
        box('Pew cap',(x,y-.27,1.195),(3.16,.11,.053),gold,.01)
        for r in [-1,1]:
            box('Carved end',(x+r*1.48,y-.06,.64),(.14,.72,1.28),dark,.065)
            box('Cushion',(x+r*1.48,y-.06,1.28),(.15,.72,.034),gold,.015)
        if i%2==0:candelabrum(sign*1.52,y,1.22+i*.056)
    for j in range(6):
        y=-7+3.68*j; x=sign*4.92
        post(x,y,0,.46,6.35,iv)
        for n in range(8):
            a=pi*n/4
            post(x+.42*cos(a),y+.42*sin(a),.35,.124,5.67,iv if n%2 else stone)
            post(x+.55*cos(a),y+.55*sin(a),.66,.018,5.36,gold)
        for r,z,h,m in [(.71,0,.12,black),(.64,.12,.17,iv),(.59,.29,.12,gold),(.55,.41,.13,iv),(.55,.57,.06,gold),(.56,5.74,.06,gold),(.59,5.80,.21,iv),(.63,6.01,.12,gold),(.69,6.13,.14,iv)]:
            post(x,y,z,r,h,m)
        if j<5:
            arch(x,y+1.84,6.2,1.84,3.8,.26,iv,True)
            arch(x-sign*.25,y+1.84,6.2,1.84,3.8,.036,gold,True)
            box('Clerestory',(sign*7.9,y+1.84,5.2),(.14,3.63,10.4),g[1 if sign==-1 else 6])
            for t in (.50,1.84,3.18):
                post(sign*7.55,y+t,0,.123,11,iv)
            for z in [1.2,5.5]: box('Mullion',(sign*7.55,y+1.84,z),(.20,3.70,.17),gold)
            lamp('Lateral window',(sign*7.2,y+1.84,4.0),(0,y+1,2.4),(.45,.65,1) if sign==-1 else (1,.61,.32),214,2.4,5)
            if j%2:wing(x-sign*.66,y-.21,4.6,.47)
        if sign==-1:
            arch(0,y,6.18,4.92,6.7,.34,iv)
            arch(0,y-.31,6.18,4.92,6.7,.04,gold)
box('Vault',(0,1,13.2),(17,26,.36),stone)
box('Sanctuary',(0,12.67,6.65),(19,.5,14),stone)
rosette(0,12.23,5.55,3.22,16)
for k in range(3): arch(0,12.11,4.95,4.06+k*.37,5.96+k*.56,.13,(iv,gold,iv)[k])
for sign in [-1,1]:
    for n in range(7):
        x=sign*(3.74+n*.7);h=5.+cos(n*.83)*2.1
        tube('Organ pipes',(x,11.86,0.),(x,11.86,h),.24,gold,24)
        tube('Mouth',(x,11.86,h-.11),(x,11.86,h),.266,frieze,24)
        box('Slit',(x,11.62,h-1.04),(.17,.035,.15),ink)
    for n in range(3):candelabrum(sign*(1.15+n*.8),8.06+n*.57,1.13+n*.41)
for i in range(4):box('Steps',(0,10.04+i*.33,.079+(.15*i)),(8.7,4.78,.16),iv,.026)
box('Altar',(0,9.,1.21),(3.85,.94,1.22),stone,.08)
for z in [.66,.77,1.58,1.77]:box('Altar frieze',(0,9.,z),(4.,1.03,.06),gold,.02)
for x in [-1.76,-1.45,-1.20,1.20,1.45,1.76]:flame(x,8.71,1.80)
wing(0,8.35,1.226,.62)
lamp('Sanctuary key',(0,11.37,5.5),(0,-2,1.5),(.98,.70,.42),1660,4.1,4.1)
lamp('Altar light',(0,8.7,4.75),(0,7.,.1),(.89,.64,.30),470,2.8,1.2)
lamp('Nave bounce',(0,-4,6),(0,3,0),(.46,.51,.89),510,4,6)
for s in [-1,1]:
    lamp('Manifold',(s*2,-.48,1.75),(s*4,2,1),(.98,.51,.17),114,.45,.45)
# The church is shifted into the right two thirds; space to the left for the title.
cam=bpy.data.cameras.new('Nave camera');c=bpy.data.objects.new('Nave camera',cam);sc.collection.objects.link(c);sc.camera=c
c.location=(0,-9.6,2.25);c.rotation_euler=(Vector((0,10,3.95))-c.location).to_track_quat('-Z','Y').to_euler()
cam.lens=27;cam.shift_x=-.11
sc.render.filepath=out('hall-final.png' if full else 'hall-preview.png')
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB'
if full:bpy.ops.wm.save_as_mainfile(filepath=out('VesperVeil.blend'))
bpy.ops.render.render(write_still=True)
