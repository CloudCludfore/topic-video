"""Bộ đồ nghề dựng bối cảnh "film": vật liệu, khối hình, kiến trúc, đồ đạc Hà Nội, đèn. Mét, Z hướng lên, máy quay ở phía -Y.

Bối cảnh mới chỉ cần sets/<tên>/canh.py có build(): gọi bat_dau(...) → vật liệu → phong(...) → đồ đạc → đèn → xong(...).
xong() tự tính set.json (khung phòng, hộp bao đồ đạc, bản đồ bóng nắng, điểm đo sáng…), không phải viết tay.
Vật liệu phải dùng Principled BSDF: màu, pháp tuyến, độ nhám được nướng ra ảnh. KHÔNG hỗ trợ kính trong suốt.
"""
import bpy, bmesh, contextlib, json, math, random, re, numpy as np
from mathutils import Vector as V, Matrix, Euler
rnd=random.Random(3); COL=None; MAT={}
def bat_dau(ten,seed=3):
    """Dọn cảnh cũ, tạo collection cho bối cảnh. Gọi đầu tiên trong build()."""
    global COL
    c=bpy.data.collections.get(ten)
    if c:
        for o in list(c.objects): bpy.data.objects.remove(o,do_unlink=True)
        bpy.data.collections.remove(c)
    for m in list(bpy.data.materials):
        if m.name.startswith('K_'): bpy.data.materials.remove(m)
    MAT.clear(); NHOM.clear(); PHONG.clear(); DEN.update(area=[],gloss=[],baked=[],points=[],sun=None,sun_cua=None,key=None)
    COL=bpy.data.collections.new(ten); bpy.context.scene.collection.children.link(COL); rnd.seed(seed)
# ---------------------------------------------------------------- materials
def new(name):
    m=bpy.data.materials.new('K_'+name); nt=m.node_tree; nt.nodes.clear(); o=nt.nodes.new('ShaderNodeOutputMaterial'); MAT[name]=m; return m,nt,o
def nd(nt,t,inp=None,**kw):
    n=nt.nodes.new(t)
    for k,v in kw.items(): setattr(n,k,v)
    for k,v in (inp or {}).items(): n.inputs[k].default_value=v
    return n
def pbr(name,c,r=.5,metal=0,var=.12,scale=8,bump=.0,bscale=60,c2=None,coat=0,trans=0,sss=0,rvar=.12,ior=1.45,emit=0,coord='Object',stretch=None):
    m,nt,o=new(name); L=nt.links.new; b=nd(nt,'ShaderNodeBsdfPrincipled',{'Metallic':metal,'Coat Weight':coat,'Transmission Weight':trans,'Subsurface Weight':sss,'IOR':ior}); b.inputs['Subsurface Scale'].default_value=.01
    tc=nd(nt,'ShaderNodeTexCoord'); src=tc.outputs[coord]
    if stretch: mp=nd(nt,'ShaderNodeMapping'); mp.inputs['Scale'].default_value=stretch; L(src,mp.inputs[0]); src=mp.outputs[0]
    n=nd(nt,'ShaderNodeTexNoise',{'Scale':scale,'Detail':6,'Roughness':.6}); L(src,n.inputs['Vector'])
    c2=c2 or tuple(x*(1-var*2.2) for x in c); mr=nd(nt,'ShaderNodeMapRange',{1:.32,2:.68}); L(n.outputs[0],mr.inputs[0])
    mx=nd(nt,'ShaderNodeMix',data_type='RGBA'); L(mr.outputs[0],mx.inputs[0]); mx.inputs[6].default_value=(*c2,1); mx.inputs[7].default_value=(*c,1); L(mx.outputs[2],b.inputs['Base Color'])
    rr=nd(nt,'ShaderNodeMapRange',{1:.3,2:.7,3:min(1,r+rvar),4:max(.02,r-rvar*.5)}); L(n.outputs[0],rr.inputs[0]); L(rr.outputs[0],b.inputs['Roughness'])
    if bump:
        n2=nd(nt,'ShaderNodeTexNoise',{'Scale':bscale,'Detail':4}); L(src,n2.inputs['Vector']); bp=nd(nt,'ShaderNodeBump',{'Strength':.6,'Distance':bump}); L(n2.outputs[0],bp.inputs['Height']); L(bp.outputs[0],b.inputs['Normal'])
    if emit: b.inputs['Emission Color'].default_value=(*c,1); b.inputs['Emission Strength'].default_value=emit
    L(b.outputs[0],o.inputs[0]); return m
def emis(name,c,s):
    m,nt,o=new(name); e=nd(nt,'ShaderNodeEmission',{'Color':(*c,1),'Strength':s}); nt.links.new(e.outputs[0],o.inputs[0]); return m
def tile_image():
    N=512; g=(np.arange(N)+.5)/N*2-1; x,y=np.meshgrid(g,g); r=np.hypot(x,y); a=np.arctan2(y,x); S=lambda d,w=.012:np.clip(.5-d/w*.5,0,1)[...,None]
    cream=np.array([.71,.62,.46]); teal=np.array([.050,.150,.175]); red=np.array([.40,.105,.055]); och=np.array([.58,.34,.10])
    im=np.tile(cream,(N,N,1)); mix=lambda im,c,m:im*(1-m)+c*m
    cr=np.hypot(1-np.abs(x),1-np.abs(y))
    im=mix(im,teal,S(cr-.62)); im=mix(im,cream,S(cr-.54)); im=mix(im,red,S(cr-.46)); im=mix(im,och,S(cr-.20-.07*np.cos(4*np.arctan2(1-np.abs(y),1-np.abs(x)))))
    pet=.30+.24*np.abs(np.cos(2*a)); im=mix(im,teal,S(r-pet)); pet=.20+.24*np.abs(np.cos(2*a)); im=mix(im,cream,S(r-pet)); pet=.12+.24*np.abs(np.cos(2*a+np.pi/2)); im=mix(im,red,S(r-pet)); im=mix(im,och,S(r-.11)); im=mix(im,teal,S(r-.045))
    dm=np.abs(np.abs(x)+np.abs(y)-1.0); 
    e=np.minimum(1-np.abs(x),1-np.abs(y)); h=np.clip(e/.018,0,1); im=mix(im,np.array([.10,.085,.07]),(1-h)[...,None])
    img=bpy.data.images.new('T_GachBong',N,N,float_buffer=True,alpha=True); px=np.ones((N,N,4),np.float32); px[...,:3]=im; px[...,3]=h; img.colorspace_settings.name='Linear Rec.709' if 'Linear Rec.709' in [i.identifier for i in img.colorspace_settings.bl_rna.properties['name'].enum_items] else img.colorspace_settings.name
    img.alpha_mode='CHANNEL_PACKED'; img.pixels.foreach_set(px.ravel()); img.pack(); return img
def tiled_floor():
    m,nt,o=new('floor'); L=nt.links.new; tc=nd(nt,'ShaderNodeTexCoord'); mp=nd(nt,'ShaderNodeMapping'); mp.inputs['Scale'].default_value=(5,5,5); L(tc.outputs['Object'],mp.inputs[0])
    im=nd(nt,'ShaderNodeTexImage'); im.image=tile_image(); L(mp.outputs[0],im.inputs[0])
    fl=nd(nt,'ShaderNodeVectorMath',operation='FLOOR'); L(mp.outputs[0],fl.inputs[0]); wn=nd(nt,'ShaderNodeTexWhiteNoise'); L(fl.outputs[0],wn.inputs['Vector'])
    n=nd(nt,'ShaderNodeTexNoise',{'Scale':3.2,'Detail':9,'Roughness':.68}); L(tc.outputs['Object'],n.inputs['Vector']); n2=nd(nt,'ShaderNodeTexNoise',{'Scale':45,'Detail':6,'Roughness':.7}); L(tc.outputs['Object'],n2.inputs['Vector'])
    hs=nd(nt,'ShaderNodeHueSaturation'); mr=nd(nt,'ShaderNodeMapRange',{3:.78,4:1.10}); L(wn.outputs['Value'],mr.inputs[0]); L(mr.outputs[0],hs.inputs['Value']); L(im.outputs[0],hs.inputs['Color'])
    d=nd(nt,'ShaderNodeMapRange',{1:.42,2:.72,3:0,4:.55}); L(n.outputs[0],d.inputs[0]); mx=nd(nt,'ShaderNodeMix',data_type='RGBA'); L(d.outputs[0],mx.inputs[0]); L(hs.outputs[0],mx.inputs[6]); mx.inputs[7].default_value=(.20,.15,.10,1)
    b=nd(nt,'ShaderNodeBsdfPrincipled'); L(mx.outputs[2],b.inputs['Base Color'])
    ad=nd(nt,'ShaderNodeMath',operation='ADD'); L(n.outputs[0],ad.inputs[0]); L(n2.outputs[0],ad.inputs[1]); r=nd(nt,'ShaderNodeMapRange',{1:.75,2:1.3,3:.20,4:.50}); L(ad.outputs[0],r.inputs[0]); L(r.outputs[0],b.inputs['Roughness'])
    h=nd(nt,'ShaderNodeMath',operation='MULTIPLY_ADD'); L(n2.outputs[0],h.inputs[0]); h.inputs[1].default_value=.12; L(im.outputs[1],h.inputs[2])
    bp=nd(nt,'ShaderNodeBump',{'Strength':.7,'Distance':.0018}); L(h.outputs[0],bp.inputs['Height']); L(bp.outputs[0],b.inputs['Normal']); L(b.outputs[0],o.inputs[0]); return m
def white_tiles():
    m,nt,o=new('wtile'); L=nt.links.new; g=nd(nt,'ShaderNodeNewGeometry'); s=nd(nt,'ShaderNodeSeparateXYZ'); L(g.outputs['Position'],s.inputs[0]); c=nd(nt,'ShaderNodeCombineXYZ')
    a=nd(nt,'ShaderNodeMath',operation='ADD'); L(s.outputs[0],a.inputs[0]); L(s.outputs[1],a.inputs[1]); L(a.outputs[0],c.inputs[0]); L(s.outputs[2],c.inputs[1])
    br=nd(nt,'ShaderNodeTexBrick',offset=0.0); 
    for k,v in {'Scale':1.0,'Brick Width':.10,'Row Height':.10,'Mortar Size':.0022,'Mortar Smooth':.3,'Color1':(.70,.72,.66,1),'Color2':(.60,.64,.59,1),'Mortar':(.20,.17,.13,1)}.items(): br.inputs[k].default_value=v
    L(c.outputs[0],br.inputs['Vector']); n=nd(nt,'ShaderNodeTexNoise',{'Scale':5,'Detail':8,'Roughness':.7}); L(g.outputs['Position'],n.inputs['Vector']); mr=nd(nt,'ShaderNodeMapRange',{1:.5,2:.8,3:0,4:.6}); L(n.outputs[0],mr.inputs[0])
    mx=nd(nt,'ShaderNodeMix',data_type='RGBA'); L(mr.outputs[0],mx.inputs[0]); L(br.outputs[0],mx.inputs[6]); mx.inputs[7].default_value=(.34,.27,.17,1); b=nd(nt,'ShaderNodeBsdfPrincipled',{'Roughness':.18}); L(mx.outputs[2],b.inputs['Base Color'])
    bp=nd(nt,'ShaderNodeBump',{'Strength':.8,'Distance':.002},invert=True); L(br.outputs[1],bp.inputs['Height']); L(bp.outputs[0],b.inputs['Normal']); L(b.outputs[0],o.inputs[0]); return m
def lime_wall():
    m,nt,o=new('wall'); L=nt.links.new; g=nd(nt,'ShaderNodeNewGeometry'); P=g.outputs['Position']; n=nd(nt,'ShaderNodeTexNoise',{'Scale':1.6,'Detail':11,'Roughness':.66}); L(P,n.inputs['Vector']); n2=nd(nt,'ShaderNodeTexNoise',{'Scale':14,'Detail':8,'Roughness':.7}); L(P,n2.inputs['Vector'])
    r=nd(nt,'ShaderNodeValToRGB'); e=r.color_ramp.elements; e[0].position=.30; e[0].color=(.085,.20,.17,1); e[1].position=.66; e[1].color=(.36,.35,.25,1); q=e.new(.44); q.color=(.13,.31,.255,1); q=e.new(.57); q.color=(.17,.36,.29,1)
    ad=nd(nt,'ShaderNodeMath',operation='MULTIPLY_ADD'); L(n2.outputs[0],ad.inputs[0]); ad.inputs[1].default_value=.16; sb=nd(nt,'ShaderNodeMath',operation='SUBTRACT'); L(n.outputs[0],sb.inputs[0]); sb.inputs[1].default_value=.07; L(sb.outputs[0],ad.inputs[2]); L(ad.outputs[0],r.inputs[0])
    b=nd(nt,'ShaderNodeBsdfPrincipled',{'Roughness':.85}); L(r.outputs[0],b.inputs['Base Color']); bp=nd(nt,'ShaderNodeBump',{'Strength':.5,'Distance':.004}); L(ad.outputs[0],bp.inputs['Height']); L(bp.outputs[0],b.inputs['Normal']); L(b.outputs[0],o.inputs[0]); return m
def weave(name,c1,c2,fu,fv):
    m,nt,o=new(name); L=nt.links.new; uv=nd(nt,'ShaderNodeUVMap'); s=nd(nt,'ShaderNodeSeparateXYZ'); L(uv.outputs[0],s.inputs[0])
    def M(op,a,b=None):
        x=nd(nt,'ShaderNodeMath',operation=op)
        for i,v in enumerate((a,b)):
            if v is None: continue
            if isinstance(v,(int,float)): x.inputs[i].default_value=v
            else: L(v,x.inputs[i])
        return x.outputs[0]
    u=M('MULTIPLY',s.outputs[0],fu); v=M('MULTIPLY',s.outputs[1],fv); par=M('MODULO',M('ADD',M('FLOOR',u),M('FLOOR',v)),2.0)
    su=M('ABSOLUTE',M('SINE',M('MULTIPLY',u,math.pi))); sv=M('ABSOLUTE',M('SINE',M('MULTIPLY',v,math.pi)))
    h=nd(nt,'ShaderNodeMix'); L(par,h.inputs[0]); L(M('MULTIPLY',M('POWER',su,.35),M('ADD',M('MULTIPLY',sv,.6),.4)),h.inputs[2]); L(M('MULTIPLY',M('POWER',sv,.35),M('ADD',M('MULTIPLY',su,.6),.4)),h.inputs[3])
    wn=nd(nt,'ShaderNodeTexWhiteNoise'); cb=nd(nt,'ShaderNodeCombineXYZ'); L(M('FLOOR',u),cb.inputs[0]); L(M('FLOOR',v),cb.inputs[1]); L(cb.outputs[0],wn.inputs['Vector'])
    mx=nd(nt,'ShaderNodeMix',data_type='RGBA'); L(M('MULTIPLY',h.outputs[0],M('ADD',M('MULTIPLY',wn.outputs[0],.45),.6)),mx.inputs[0]); mx.inputs[6].default_value=(*c2,1); mx.inputs[7].default_value=(*c1,1)
    b=nd(nt,'ShaderNodeBsdfPrincipled',{'Roughness':.55}); L(mx.outputs[2],b.inputs['Base Color']); bp=nd(nt,'ShaderNodeBump',{'Strength':1,'Distance':.0025}); L(h.outputs[0],bp.inputs['Height']); L(bp.outputs[0],b.inputs['Normal']); L(b.outputs[0],o.inputs[0]); return m
# ---------------------------------------------------------------- geometry helpers
def obj(name,vs,fs,mat,loc=(0,0,0),rot=(0,0,0),sc=1,smooth=True,uv=None,bevel=0,sharp=.7):
    me=bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in vs],[],fs); me.materials.append(MAT[mat])
    if uv: 
        l=me.uv_layers.new(name='UVMap'); l.data.foreach_set('uv',np.array(uv,np.float32).ravel())
    if smooth: me.polygons.foreach_set('use_smooth',np.ones(len(fs),bool)); me.set_sharp_from_angle(angle=sharp)
    o=bpy.data.objects.new(name,me); COL.objects.link(o); o.location=loc; o.rotation_euler=rot; o.scale=(sc,)*3 if isinstance(sc,(int,float)) else sc
    if bevel: b=o.modifiers.new('b','BEVEL'); b.width=bevel; b.segments=3; b.limit_method='ANGLE'
    return o
def box(name,a,b,mat,bevel=.004,rot=(0,0,0)):
    a,b=V(a),V(b); c=(a+b)/2; h=(b-a)/2; vs=[(sx*h.x,sy*h.y,sz*h.z) for sx in(-1,1) for sy in(-1,1) for sz in(-1,1)]
    return obj(name,vs,[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)],mat,c,rot,bevel=bevel,smooth=bool(bevel))
def lathe(name,prof,mat,loc=(0,0,0),rot=(0,0,0),sc=1,seg=56,sharp=.7,wob=0):
    vs=[];fs=[];uv=[]; n=len(prof); L=[0]
    for i in range(1,n): L.append(L[-1]+math.dist(prof[i],prof[i-1]))
    for i,(r,z) in enumerate(prof):
        for j in range(seg):
            a=2*math.pi*j/seg; rr=r*(1+wob*math.sin(3*a+z*9)); vs.append((rr*math.cos(a),rr*math.sin(a),z))
    for i in range(n-1):
        for j in range(seg):
            k=(j+1)%seg; fs.append((i*seg+j,i*seg+k,(i+1)*seg+k,(i+1)*seg+j)); uv+=[(j/seg,L[i]/L[-1]),((j+1)/seg,L[i]/L[-1]),((j+1)/seg,L[i+1]/L[-1]),(j/seg,L[i+1]/L[-1])]
    return obj(name,vs,fs,mat,loc,rot,sc,uv=uv,sharp=sharp)
def tube(name,pts,r,mat,loc=(0,0,0),rot=(0,0,0),seg=10,closed=False,sc=1):
    pts=[V(p) for p in pts]; n=len(pts); rs=r if isinstance(r,(list,tuple)) else [r]*n; vs=[];fs=[]; up=None
    for i,p in enumerate(pts):
        d=((pts[(i+1)%n] if closed or i<n-1 else p)-(pts[i-1] if closed or i>0 else p)).normalized()
        if up is None: up=d.orthogonal().normalized()
        up=(up-d*up.dot(d)).normalized(); s=d.cross(up)
        for j in range(seg): a=2*math.pi*j/seg; vs.append(p+(up*math.cos(a)+s*math.sin(a))*rs[i])
    for i in range(n if closed else n-1):
        for j in range(seg): k=(j+1)%seg; q=(i+1)%n; fs.append((i*seg+j,i*seg+k,q*seg+k,q*seg+j))
    if not closed: fs+= [tuple(reversed(range(seg))),tuple(range((n-1)*seg,n*seg))]
    return obj(name,vs,fs,mat,loc,rot,sc)
def ring(name,R,r,mat,loc,rot=(0,0,0),seg=48): return tube(name,[(R*math.cos(2*math.pi*i/seg),R*math.sin(2*math.pi*i/seg),0) for i in range(seg)],r,mat,loc,rot,closed=True)
def text(name,s,size,mat,loc,rot,ext=.0004,align='CENTER'):
    c=bpy.data.curves.new(name,'FONT'); c.body=s; c.size=size; c.extrude=ext; c.align_x=align; c.materials.append(MAT[mat]); o=bpy.data.objects.new(name,c); COL.objects.link(o); o.location=loc; o.rotation_euler=rot; return o
def join(objs,name):
    dg=bpy.context.evaluated_depsgraph_get; bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0]
    for o in objs:
        for m in list(o.modifiers):
            with bpy.context.temp_override(object=o,active_object=o): bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.join(); objs[0].name=name; bpy.ops.object.transform_apply(location=False,rotation=False,scale=False); return objs[0]
def copy(o,loc,rot=None,sc=None):
    c=o.copy(); COL.objects.link(c); c.location=loc
    if rot is not None: c.rotation_euler=rot
    if sc: c.scale=(sc,)*3
    return c
# ---------------------------------------------------------------- props
def pot(loc,R,H,mat='alu',lid=True,handles=True):
    t=.0025; lathe('Noi',[(0,0),(R*.92,0),(R,.012),(R,H),(R+.008,H+.003),(R+.008,H+.006),(R-t,H+.004),(R-t,.014),(0,.012)],mat,loc)
    x,y,z=loc
    if lid:
        lathe('Vung',[(R+.007,0),(R+.007,.006),(R*.9,.018),(R*.5,.034),(0,.040)],mat,(x,y,z+H+.004)); lathe('Num',[(.006,0),(.006,.012),(.016,.018),(.016,.028),(0,.032)],'black',(x,y,z+H+.043))
    if handles:
        for s in(1,-1): tube('Quai',[(x+s*(R),y-.035,z+H*.78),(x+s*(R+.028),y-.03,z+H*.8),(x+s*(R+.034),y,z+H*.8),(x+s*(R+.028),y+.03,z+H*.8),(x+s*R,y+.035,z+H*.78)],.005,mat)
def bowl(loc,R=.06,mat='ceramic'):
    H=R*.85; lathe('Bat',[(0,.006),(R*.42,.006),(R*.42,0),(R*.48,0),(R*.50,.010),(R*.82,H*.45),(R,H),(R*.97,H),(R*.78,H*.47),(R*.4,.014),(0,.012)],mat,loc); x,y,z=loc
    ring('Vien',R*.985,.0016,'cobalt',(x,y,z+H)); ring('Vien2',R*.86,.0014,'cobalt',(x,y,z+H*.52))
def basket(loc,R,H,mat='bamboo',rot=(0,0,0)):
    o=lathe('Ro',[(0,.004),(R*.62,.004),(R*.85,H*.35),(R,H),(R*.975,H),(R*.82,H*.36),(R*.6,.012),(0,.012)],mat,loc,rot); M=Euler(rot).to_matrix(); r=ring('Vanh',R,.007,'bambood',V(loc)+M@V((0,0,H)),rot); return o
def leafmesh(L,W,curl=.4,n=7):
    vs=[];fs=[]
    for i in range(n):
        t=i/(n-1); w=W*math.sin(math.pi*min(1,t**.7*.97+.03)); x=L*t; z=-curl*L*t*t
        vs+=[(x,-w,z+w*.35),(x,0,z),(x,w,z+w*.35)]
    for i in range(n-1): a=i*3; fs+=[(a,a+3,a+4,a+1),(a+1,a+4,a+5,a+2)]
    return vs,fs
def greens(loc,n,L,spread,mat='leaf2',yaw=0,name='Rau'):
    vs=[];fs=[];sv=[];objs=[]
    for i in range(n):
        d=V((1,rnd.gauss(0,spread),rnd.uniform(.05,.55))).normalized(); l=L*rnd.uniform(.7,1.1); p0=V((rnd.uniform(-.02,.02),rnd.gauss(0,.035),rnd.uniform(0,.05))); p1=p0+d*l*.7; p2=p0+d*l+V((0,0,-.10*l)); sv.append([p0,p0.lerp(p1,.5),p1,p2])
        for k in range(5):
            t=rnd.uniform(.45,1); p=p0.lerp(p2,t); a,b=leafmesh(rnd.uniform(.05,.085),rnd.uniform(.010,.018),rnd.uniform(.1,.8)); R=Euler((rnd.uniform(-1,1),rnd.uniform(-.9,.4),rnd.uniform(-1.3,1.3))).to_matrix(); o=len(vs); vs+=[p+R@V(v) for v in a]; fs+=[tuple(q+o for q in f) for f in b]
    obj(name,vs,fs,mat,loc,(0,0,yaw),sharp=3)
    for s in sv: tube(name+'_c',s,.0026,'stem',loc,(0,0,yaw),seg=6)
def stool(loc,yaw,mat='redpl'):
    H=.27; a=.135; b=.165; ob=[]
    ob.append(box('s',(-a,-a,H-.022),(a,a,H),mat,.012))
    for sx in(1,-1):
        for sy in(1,-1):
            t=V((sx*(a-.016),sy*(a-.016),H-.012)); f=V((sx*(b-.012),sy*(b-.012),0)); vs=[]
            for p,w in((t,.026),(f,.019)):
                vs+=[p+V((-w*sx,0,0)),p+V((sx*.006,0,0)),p+V((sx*.006,sy*.006,0)),p+V((-w*sx,sy*.006,0)), p+V((0,-w*sy,0)),p+V((sx*.0061,-w*sy,0)),p+V((sx*.0061,sy*.0061,0)),p+V((0,sy*.0061,0))]
            F=[]
            for k in(0,4): F+=[(k,k+1,k+9,k+8),(k+1,k+2,k+10,k+9),(k+2,k+3,k+11,k+10),(k+3,k,k+8,k+11),(k+8,k+9,k+10,k+11)]
            ob.append(obj('l',vs,F,mat))
    for s in(1,-1):
        for z,k in((.175,.147),(.09,.155)):
            ob.append(box('r',(-k,s*k-.004,z-.012),(k,s*k+.004,z+.012),mat,.003)); ob.append(box('r',(s*k-.004,-k,z-.012),(s*k+.004,k,z+.012),mat,.003))
    ring_=ob[0]; o=join(ob,'Ghe_nhua_do'); o.data.transform(Matrix.Translation(o.location)); o.location=loc; o.rotation_euler=(0,0,yaw); return o
def garlic(loc,s=1): lathe('Toi',[(0,0),(.016,.002),(.024,.014),(.020,.028),(.008,.038),(.004,.052),(0,.053)],'garlic',loc,(rnd.uniform(-.5,.5),rnd.uniform(-.5,.5),0),s,seg=14,wob=.06)
def chili(loc,rot): tube('Ot',[(0,0,0),(.018,.001,.001),(.038,.004,0),(.055,.011,-.002)],[.0045,.0055,.0042,.0008],'chili',loc,rot,seg=8); 
def light(name,typ,loc,e,col,size=1,target=None,**kw):
    l=bpy.data.lights.new(name,typ); l.energy=e; l.color=col; o=bpy.data.objects.new(name,l); COL.objects.link(o); o.location=loc
    if typ=='AREA': l.shape='RECTANGLE'; l.size=size[0]; l.size_y=size[1]
    if target is not None: o.rotation_euler=(V(target)-V(loc)).to_track_quat('-Z','Y').to_euler()
    for k,v in kw.items(): setattr(l,k,v)
    return o
def steam_mat():
    m,nt,o=new('steam'); L=nt.links.new; tc=nd(nt,'ShaderNodeTexCoord'); mp=nd(nt,'ShaderNodeMapping'); L(tc.outputs['UV'],mp.inputs[0]); mp.inputs['Scale'].default_value=(1.3,1.9,1); mp.inputs['Location'].driver_add('default_value',1).driver.expression='-frame*0.0135'
    ns=nd(nt,'ShaderNodeTexNoise',{'Scale':2.4,'Detail':5,'Roughness':.55,'Distortion':.9},noise_dimensions='4D'); L(mp.outputs[0],ns.inputs['Vector']); ns.inputs['W'].driver_add('default_value').driver.expression='frame*0.008'
    s=nd(nt,'ShaderNodeSeparateXYZ'); L(tc.outputs['UV'],s.inputs[0])
    def M(op,a,b,c=None):
        x=nd(nt,'ShaderNodeMath',operation=op)
        for i,v in enumerate((a,b,c)):
            if v is None: continue
            if isinstance(v,(int,float)): x.inputs[i].default_value=v
            else: L(v,x.inputs[i])
        return x.outputs[0]
    ux=M('ABSOLUTE',M('MULTIPLY_ADD',s.outputs[0],2.,-1.),0); ed=nd(nt,'ShaderNodeMapRange',{1:.15,2:.95,3:1,4:0},interpolation_type='SMOOTHSTEP'); L(ux,ed.inputs[0]); up=nd(nt,'ShaderNodeMapRange',{1:.25,2:1,3:1,4:0},interpolation_type='SMOOTHSTEP'); L(s.outputs[1],up.inputs[0]); dn=nd(nt,'ShaderNodeMapRange',{1:0,2:.12}); L(s.outputs[1],dn.inputs[0]); th=nd(nt,'ShaderNodeMapRange',{1:.42,2:.78}); L(ns.outputs[0],th.inputs[0])
    al=M('MULTIPLY',M('MULTIPLY',M('MULTIPLY',ed.outputs[0],up.outputs[0]),dn.outputs[0]),M('MULTIPLY',th.outputs[0],.62)); tr=nd(nt,'ShaderNodeBsdfTransparent'); em=nd(nt,'ShaderNodeEmission',{'Color':(1,.90,.76,1),'Strength':1.25}); mx=nd(nt,'ShaderNodeMixShader'); L(al,mx.inputs[0]); L(tr.outputs[0],mx.inputs[1]); L(em.outputs[0],mx.inputs[2]); L(mx.outputs[0],o.inputs[0])


# ================================================================ từ đây trở xuống: phần dùng cho bối cảnh mới
NHOM = []     # món đồ đã đặt: {"ten", "objs", "chan", "treo"}
PHONG = {}    # khung phòng do phong() ghi
DEN = {"area": [], "gloss": [], "baked": [], "points": [], "sun": None, "sun_cua": None, "key": None}
EMIS_PHU = ("beam", "beam2", "dust", "steam")
CFG_OUT = None  # xong() ghi; xuat.py / xem.py lưu thành set.json


# ---------------------------------------------------------------- vật liệu
def _toan(nt, op, a, b=None, c=None):
    x = nd(nt, "ShaderNodeMath", operation=op)
    for i, v in enumerate((a, b, c)):
        if isinstance(v, (int, float)):
            x.inputs[i].default_value = v
        elif v is not None:
            nt.links.new(v, x.inputs[i])
    return x.outputs[0]


def _tron(nt, k, a, b):
    """Trộn hai màu (bộ 3 số hoặc socket) theo k."""
    m = nd(nt, "ShaderNodeMix", data_type="RGBA")
    for i, v in ((0, k), (6, a), (7, b)):
        if isinstance(v, tuple):
            m.inputs[i].default_value = (*v[:3], 1)
        elif isinstance(v, (int, float)):
            m.inputs[i].default_value = v
        else:
            nt.links.new(v, m.inputs[i])
    return m.outputs[2]


def _dai(nt, v, a, b, c=0.0, d=1.0):
    m = nd(nt, "ShaderNodeMapRange", {1: a, 2: b, 3: c, 4: d})
    nt.links.new(v, m.inputs[0])
    return m.outputs[0]


def _nhieu(nt, vec, scale, detail=6, rough=.6, meo=0):
    n = nd(nt, "ShaderNodeTexNoise", {"Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": meo})
    nt.links.new(vec, n.inputs["Vector"])
    return n.outputs[0]


def _pbsdf(nt, o, mau, nham, cao=None, day=.002, **kw):
    b = nd(nt, "ShaderNodeBsdfPrincipled", kw)
    for k, v in (("Base Color", mau), ("Roughness", nham)):
        if isinstance(v, tuple):
            b.inputs[k].default_value = (*v[:3], 1)
        elif isinstance(v, (int, float)):
            b.inputs[k].default_value = v
        else:
            nt.links.new(v, b.inputs[k])
    if cao is not None:
        bp = nd(nt, "ShaderNodeBump", {"Strength": .7, "Distance": day})
        nt.links.new(cao, bp.inputs["Height"])
        nt.links.new(bp.outputs[0], b.inputs["Normal"])
    nt.links.new(b.outputs[0], o.inputs[0])
    return b


def _vi_tri(nt):
    return nd(nt, "ShaderNodeNewGeometry").outputs["Position"]


def _vat(nt):
    return nd(nt, "ShaderNodeTexCoord").outputs["Object"]


def son_tuong(name="tuong", c=(.66, .60, .44), c2=None, loang=.5, am=.4, nham=.8):
    """Tường sơn/quét ve: màu loang nhẹ, vệt ẩm sẫm sát chân tường (nhà Hà Nội hay nồm), mặt lăn sơn. loang/am 0–1."""
    m, nt, o = new(name)
    P = _vi_tri(nt)
    c2 = c2 or tuple(x * .72 for x in c)
    n1, n2, n3 = _nhieu(nt, P, 1.3, 9, .62), _nhieu(nt, P, 9, 8, .7), _nhieu(nt, P, 160, 3, .5)
    mau = _tron(nt, _toan(nt, "MULTIPLY", _dai(nt, _toan(nt, "MULTIPLY_ADD", n2, .25, n1), .52, .86), loang), c, c2)
    s = nd(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(P, s.inputs[0])
    chan = _dai(nt, _toan(nt, "MULTIPLY_ADD", n1, -.9, s.outputs[2]), -.45, .12, 1, 0)
    mau = _tron(nt, _toan(nt, "MULTIPLY", chan, am), mau, tuple(x * .5 for x in c2))
    _pbsdf(nt, o, mau, nham, _toan(nt, "MULTIPLY_ADD", n3, .35, n2), .0016)
    return m


def _o_gach(nt, vec, w, h, lech=0.0, mach=.002):
    """Lưới gạch trên mặt phẳng xy của vec → (mặt nạ mạch, số ngẫu nhiên mỗi viên)."""
    br = nd(nt, "ShaderNodeTexBrick", offset=lech)
    for k, v in {"Scale": 1.0, "Brick Width": w, "Row Height": h, "Mortar Size": mach, "Mortar Smooth": .25, "Bias": 0.0,
                 "Color1": (0, 0, 0, 1), "Color2": (1, 1, 1, 1), "Mortar": (0, 0, 0, 1)}.items():
        br.inputs[k].default_value = v
    nt.links.new(vec, br.inputs["Vector"])
    return br.outputs[1], br.outputs[0]


def gach_men(name="san", c=(.62, .56, .46), van=(.40, .30, .20), o_gach=.6, bong=.10, mach=(.34, .30, .24)):
    """Sàn gạch men bóng 60×60 giả đá (nhà phố, chung cư). c = màu nền, van = màu vân."""
    m, nt, o = new(name)
    P = _vi_tri(nt)
    mask, rd = _o_gach(nt, P, o_gach, o_gach)
    doi = nd(nt, "ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    nt.links.new(rd, doi.inputs[0])
    doi.inputs[1].default_value = (17.3, 9.1, 23.7)
    nt.links.new(P, doi.inputs[2])
    v1 = _nhieu(nt, doi.outputs[0], 1.7, 8, .62, 1.6)
    soi = _dai(nt, _toan(nt, "ABSOLUTE", _toan(nt, "SUBTRACT", v1, .5)), 0, .045, 1, 0)
    may = _nhieu(nt, doi.outputs[0], 3.2, 6, .6, .6)
    mau = _tron(nt, _dai(nt, may, .35, .75, 0, .45), c, van)
    mau = _tron(nt, _toan(nt, "MULTIPLY", soi, _dai(nt, may, .4, .7, .15, .7)), mau, van)
    ban = _nhieu(nt, P, 2.6, 9, .68)
    mau = _tron(nt, mask, mau, mach)
    nham = _toan(nt, "ADD", _dai(nt, ban, .35, .75, bong, bong + .16), _toan(nt, "MULTIPLY", mask, .5))
    _pbsdf(nt, o, mau, nham, _toan(nt, "SUBTRACT", 1, mask), .0012)
    return m


def granito(name="san", nen=(.34, .33, .30), da=((.10, .09, .08), (.62, .58, .50), (.42, .16, .09)), hat=.016, o_gach=.4, bong=.22):
    """Sàn granito mài (khu tập thể, trường học, nhà cũ Hà Nội): hạt đá nhiều màu trong nền xi măng."""
    m, nt, o = new(name)
    P = _vi_tri(nt)
    vo = nd(nt, "ShaderNodeTexVoronoi", {"Scale": 1 / hat, "Randomness": 1.0})
    nt.links.new(P, vo.inputs["Vector"])
    s = nd(nt, "ShaderNodeSeparateColor")
    nt.links.new(vo.outputs["Color"], s.inputs[0])
    mau = _tron(nt, _dai(nt, _nhieu(nt, P, 2.2, 8, .65), .35, .7, 0, .5), nen, tuple(x * .7 for x in nen))
    hat_co = _toan(nt, "MULTIPLY", _toan(nt, "GREATER_THAN", s.outputs[1], .38), _dai(nt, vo.outputs["Distance"], .42, .50, 1, 0))
    d = _tron(nt, _toan(nt, "GREATER_THAN", s.outputs[0], .45), da[0], da[1])
    d = _tron(nt, _toan(nt, "GREATER_THAN", s.outputs[0], .80), d, da[2])
    mask, _ = _o_gach(nt, P, o_gach, o_gach, 0, .0015)
    mau = _tron(nt, mask, _tron(nt, hat_co, mau, d), tuple(x * .35 for x in nen))
    _pbsdf(nt, o, mau, _dai(nt, _nhieu(nt, P, 3, 9, .7), .35, .75, bong, bong + .22), _toan(nt, "SUBTRACT", 1, mask), .0008)
    return m


def san_go(name="san", c=(.30, .15, .065), dai=.9, rong=.12, bong=.28):
    """Sàn gỗ ghép thanh chạy theo trục X; mỗi thanh một sắc độ, có vân dọc."""
    m, nt, o = new(name)
    P = _vi_tri(nt)
    mask, rd = _o_gach(nt, P, dai, rong, .37, .0009)
    mp = nd(nt, "ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    nt.links.new(rd, mp.inputs[0])
    mp.inputs[1].default_value = (31, 17, 5)
    nt.links.new(P, mp.inputs[2])
    st = nd(nt, "ShaderNodeVectorMath", operation="MULTIPLY")
    nt.links.new(mp.outputs[0], st.inputs[0])
    st.inputs[1].default_value = (1.2, 16, 1)
    van = _nhieu(nt, st.outputs[0], 3.2, 8, .62, .8)
    mau = _tron(nt, _dai(nt, van, .3, .72), tuple(x * .45 for x in c), c)
    hs = nd(nt, "ShaderNodeHueSaturation")
    nt.links.new(mau, hs.inputs["Color"])
    nt.links.new(_dai(nt, rd, 0, 1, .72, 1.25), hs.inputs["Value"])
    mau = _tron(nt, mask, hs.outputs[0], tuple(x * .12 for x in c))
    _pbsdf(nt, o, mau, _dai(nt, van, .3, .7, bong + .14, bong), _toan(nt, "SUBTRACT", _toan(nt, "MULTIPLY", van, .25), mask), .0012)
    return m


def _ve_gach(kieu, mau):
    """Ảnh một viên gạch bông 20×20 (kênh A = độ cao, mạch vữa = 0). kieu: hoa | sao | hop."""
    if kieu == "hoa" and mau is None:
        return tile_image()
    N = 512
    g = (np.arange(N) + .5) / N * 2 - 1
    x, y = np.meshgrid(g, g)
    r, a = np.hypot(x, y), np.arctan2(y, x)
    nen, dam, nhan, phu = [np.array(q) for q in (mau or ((.66, .60, .48), (.045, .10, .13), (.36, .12, .07), (.50, .40, .22)))]
    S = lambda d, w=.012: np.clip(.5 - d / w * .5, 0, 1)[..., None]  # noqa: E731
    mix = lambda im, c, k: im * (1 - k) + c * k  # noqa: E731
    im = np.tile(nen, (N, N, 1))
    if kieu == "hop":  # hình hộp nổi 3 sắc độ, kiểu gạch biệt thự thời Pháp
        u, v = np.abs(x), y
        im = mix(im, phu, S(np.abs(v) - 1 + u * .5 - .0))
        im = mix(im, dam, S(np.maximum(-x, np.abs(v + .5 * 0) - (1 - u * .5) + .5)))
        im = mix(im, nen, S(np.abs(x) / 1.0 + np.abs(y) / .5 - 1))
    else:
        k = np.pi / 4
        sao = np.abs((a + k / 2) % k - k / 2)
        cao = .78 - .62 * sao / (k / 2) * .72
        im = mix(im, dam, S(r - cao - .05))
        im = mix(im, nhan if kieu == "sao" else phu, S(r - cao + .03))
        im = mix(im, nen, S(r - .30))
        im = mix(im, dam, S(np.abs(r - .20) - .025))
        im = mix(im, nhan, S(r - .10))
        cr = np.hypot(1 - np.abs(x), 1 - np.abs(y))
        im = mix(im, nhan, S(cr - .34))
        im = mix(im, nen, S(cr - .25))
        im = mix(im, dam, S(cr - .13))
    h = np.clip(np.minimum(1 - np.abs(x), 1 - np.abs(y)) / .018, 0, 1)
    im = mix(im, np.array([.10, .085, .07]), (1 - h)[..., None])
    return _anh_np("T_gach_" + kieu, np.dstack([im, h]))


def _anh_np(name, a):
    """Mảng [cao, rộng, 3|4] màu tuyến tính 0–1, hàng 0 = mép dưới → ảnh Blender."""
    h, w = a.shape[:2]
    img = bpy.data.images.new(name, w, h, float_buffer=True, alpha=True)
    px = np.ones((h, w, 4), np.float32)
    px[..., :a.shape[2]] = a
    if "Linear Rec.709" in [i.identifier for i in img.colorspace_settings.bl_rna.properties["name"].enum_items]:
        img.colorspace_settings.name = "Linear Rec.709"
    img.alpha_mode = "CHANNEL_PACKED"
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img


def gach_bong(name="san", kieu="sao", mau=None, o_gach=.2, cu=.5):
    """Sàn gạch bông xi măng. kieu: "hoa" (bếp Việt), "sao" (sao 8 cánh), "hop" (hình hộp nổi). mau = (nền, đậm, nhấn, phụ).
    cu 0–1 = độ cũ, xỉn."""
    m, nt, o = new(name)
    P = _vi_tri(nt)
    sc = nd(nt, "ShaderNodeVectorMath", operation="SCALE")
    nt.links.new(P, sc.inputs[0])
    sc.inputs["Scale"].default_value = 1 / o_gach
    im = nd(nt, "ShaderNodeTexImage")
    im.image = _ve_gach(kieu, mau)
    nt.links.new(sc.outputs[0], im.inputs[0])
    fl = nd(nt, "ShaderNodeVectorMath", operation="FLOOR")
    nt.links.new(sc.outputs[0], fl.inputs[0])
    wn = nd(nt, "ShaderNodeTexWhiteNoise")
    nt.links.new(fl.outputs[0], wn.inputs["Vector"])
    hs = nd(nt, "ShaderNodeHueSaturation")
    nt.links.new(_dai(nt, wn.outputs["Value"], 0, 1, .80, 1.10), hs.inputs["Value"])
    nt.links.new(im.outputs[0], hs.inputs["Color"])
    n1, n2 = _nhieu(nt, P, 3.2, 9, .68), _nhieu(nt, P, 45, 6, .7)
    mau_ = _tron(nt, _dai(nt, n1, .42, .72, 0, cu), hs.outputs[0], (.20, .15, .10))
    _pbsdf(nt, o, mau_, _dai(nt, _toan(nt, "ADD", n1, n2), .75, 1.3, .20, .50), _toan(nt, "MULTIPLY_ADD", n2, .12, im.outputs[1]), .0018)
    return m


def gach_op(name="gach_op", c=(.70, .72, .66), c2=None, rong=.10, cao=.10, mach=(.20, .17, .13), lech=0.0, bong=.16, ban=.4):
    """Gạch ốp tường (bếp, WC, quán ăn, mặt tiền). lech=.5: xếp so le kiểu thẻ."""
    m, nt, o = new(name)
    P = _vi_tri(nt)
    s, cb = nd(nt, "ShaderNodeSeparateXYZ"), nd(nt, "ShaderNodeCombineXYZ")
    nt.links.new(P, s.inputs[0])
    nt.links.new(_toan(nt, "ADD", s.outputs[0], s.outputs[1]), cb.inputs[0])
    nt.links.new(s.outputs[2], cb.inputs[1])
    mask, rd = _o_gach(nt, cb.outputs[0], rong, cao, lech, .0022)
    mau = _tron(nt, rd, c, c2 or tuple(x * .86 for x in c))
    mau = _tron(nt, _dai(nt, _nhieu(nt, P, 5, 8, .7), .5, .8, 0, ban), mau, tuple(a * .5 + b * .3 for a, b in zip(c, mach)))
    _pbsdf(nt, o, _tron(nt, mask, mau, mach), _toan(nt, "MULTIPLY_ADD", mask, .5, bong), _toan(nt, "SUBTRACT", 1, mask), .002)
    return m


def go(name, c=(.27, .125, .05), truc="z", bong=.38, van=.55):
    """Gỗ có vân dọc theo trục riêng của vật (x | y | z): dùng đúng trục dài của thanh gỗ. bong nhỏ = đánh vecni bóng."""
    m, nt, o = new(name)
    k = {"x": (1.3, 17, 17), "y": (17, 1.3, 17), "z": (17, 17, 1.3)}[truc]
    st = nd(nt, "ShaderNodeVectorMath", operation="MULTIPLY")
    nt.links.new(_vat(nt), st.inputs[0])
    st.inputs[1].default_value = k
    n = _nhieu(nt, st.outputs[0], 2.6, 8, .62, 1.1)
    mau = _tron(nt, _dai(nt, n, .30, .70), tuple(x * (1 - van) for x in c), c)
    _pbsdf(nt, o, mau, _dai(nt, n, .3, .7, bong + .14, bong), n, .0006, **{"Coat Weight": .25 if bong < .35 else 0})
    return m


def vai(name, c=(.42, .36, .28), c2=None, soi=260, nham=.92):
    """Vải dệt: sợi ngang dọc nhỏ, màu loang nhẹ. Dùng cho sofa, rèm, gối, khăn trải bàn."""
    m, nt, o = new(name)
    v = _vat(nt)
    s = nd(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(v, s.inputs[0])
    w = [_toan(nt, "ABSOLUTE", _toan(nt, "SINE", _toan(nt, "MULTIPLY", a, soi * 3.1416))) for a in s.outputs]
    h = _toan(nt, "MULTIPLY", _toan(nt, "ADD", _toan(nt, "ADD", w[0], w[1]), w[2]), .34)
    c2 = c2 or tuple(x * .66 for x in c)
    mau = _tron(nt, _toan(nt, "MULTIPLY_ADD", h, .5, _dai(nt, _nhieu(nt, v, 6, 6, .6), .3, .7, 0, .5)), c2, c)
    _pbsdf(nt, o, mau, nham, h, .0007)
    return m


def da_hat(name="da", c=(.10, .095, .09), hat=(.42, .38, .34), min_=.006, bong=.12):
    """Đá granite đánh bóng lấm tấm: mặt bàn, bậc cửa, bậu cửa sổ."""
    m, nt, o = new(name)
    P = _vi_tri(nt)
    n = _nhieu(nt, P, 1 / min_, 4, .75)
    mau = _tron(nt, _dai(nt, n, .52, .66), c, hat)
    _pbsdf(nt, o, _tron(nt, _dai(nt, _nhieu(nt, P, 7, 5, .6), .4, .7, 0, .5), mau, tuple(x * .6 for x in c)), bong)
    return m


def anh_ve(name, a, nham=.6):
    """Vật liệu từ mảng ảnh numpy [cao, rộng, 3] (màu tuyến tính, hàng 0 = mép dưới); đặt lên tam(). Dùng cho tranh, lịch, biển hiệu,
    màn hình (màn hình KHÔNG phát sáng: muốn sáng thì thêm đèn nhỏ)."""
    m, nt, o = new(name)
    im = nd(nt, "ShaderNodeTexImage")
    im.image = _anh_np("T_" + name, a)
    uv = nd(nt, "ShaderNodeUVMap")
    uv.uv_map = "UVMap"
    nt.links.new(uv.outputs[0], im.inputs[0])
    _pbsdf(nt, o, im.outputs[0], nham)
    return m


# ---------------------------------------------------------------- khối hình thêm
def tam(name, w, h, mat, loc=(0, 0, 0), rot=(0, 0, 0)):
    """Tấm phẳng rộng w cao h, mặt quay về -Y, có UV 0–1 (tranh, lịch, biển hiệu, màn hình)."""
    return obj(name, [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [(0, 1, 2, 3)], mat, loc, rot,
               smooth=False, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])


def tam_guong(w, h, loc=(0, 0, 0), rot=(0, 0, 0), tron=False, name="Mat_guong"):
    """MẶT GƯƠNG phản chiếu thật (cả phòng lẫn nhân vật): tấm phẳng w × h mét, mặt soi quay về -Y; tron=True: hình bầu dục. Chỉ là mặt kính: tự dựng
    khung và lưng gương quanh nó, để mặt kính nhô trước lưng ít nhất 5 mm. Tối đa 3 mặt phẳng gương mỗi phòng; không dùng cho đồ cử động."""
    if "guong_soi" not in MAT:
        m, nt, o = new("guong_soi")
        b = nd(nt, "ShaderNodeBsdfPrincipled")
        for k, v in (("Base Color", (.88, .90, .885, 1)), ("Metallic", 1), ("Roughness", .02)):
            b.inputs[k].default_value = v
        nt.links.new(b.outputs[0], o.inputs[0])
    if tron:
        g = [(math.cos(2 * math.pi * i / 64) / 2, math.sin(2 * math.pi * i / 64) / 2) for i in range(64)]
    else:
        g = [(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)]
    o = obj(name, [(x * w, 0, z * h) for x, z in g], [tuple(range(len(g)))], "guong_soi", loc, rot, smooth=False, uv=[(x + .5, z + .5) for x, z in g])
    o["guong"], o["co"] = 2 if tron else 1, [w, h]
    return o


def goi(name, kich, mat, loc=(0, 0, 0), rot=(0, 0, 0), vuong=5, n=9):
    """Khối mềm bo tròn (đệm, gối, vỏ nhựa, yên xe). kich = (dài, sâu, cao); vuong 2 = hình cầu dẹt … 10 = gần như hộp."""
    vs, fs = {}, []
    g = [2 * i / n - 1 for i in range(n + 1)]
    ds = []

    def p(q):
        k = sum(abs(t) ** vuong for t in q) ** (1 / vuong)
        key = tuple(round(t, 5) for t in q)
        if key not in vs:
            vs[key] = len(ds)
            ds.append(tuple(t / k * s / 2 for t, s in zip(q, kich)))
        return vs[key]
    for ax in range(3):
        for sg in (-1, 1):
            f = lambda a, b: (sg, a, b) if ax == 0 else (b, sg, a) if ax == 1 else (a, b, sg)  # noqa: E731
            for i in range(n):
                for j in range(n):
                    q = [p(f(g[i], g[j])), p(f(g[i + 1], g[j])), p(f(g[i + 1], g[j + 1])), p(f(g[i], g[j + 1]))]
                    fs.append(tuple(q if sg > 0 else q[::-1]))
    return obj(name, ds, fs, mat, loc, rot, sharp=3)


def dun(name, pts, mat, day, loc=(0, 0, 0), rot=(0, 0, 0), bevel=.004):
    """Tấm cắt theo đường viền: pts = [(x, z)…] ngược chiều kim đồng hồ nhìn từ -Y, dày `day` theo Y (nan ghế uốn, đầu hồi, yếm xe…)."""
    n = len(pts)
    vs = [(x, -day / 2, z) for x, z in pts] + [(x, day / 2, z) for x, z in pts]
    fs = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))] + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)]
    return obj(name, vs, fs, mat, loc, rot, bevel=bevel)


@contextlib.contextmanager
def khoi(ten, loc=(0, 0, 0), yaw=0, chan=True, treo=False):
    """Gom mọi khối tạo bên trong thành MỘT món đồ: dựng quanh gốc toạ độ, mặt trước quay về -Y, rồi được đặt vào loc và xoay yaw độ.

    with khoi("ghế đẩu", (1, .5, 0), yaw=30): box(...); tube(...)
    chan=False: đồ mỏng/nhỏ, người đi xuyên được (thảm, dép). treo=True: treo tường/trần, bỏ kiểm "lơ lửng"."""
    cu = set(COL.objects)
    yield
    T = Matrix.Translation(loc) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
    moi = [o for o in COL.objects if o not in cu]
    for o in moi:
        o.matrix_basis = T @ o.matrix_basis
    NHOM.append({"ten": ten, "objs": moi, "chan": chan, "treo": treo, "loc": tuple(loc), "yaw": yaw})


@contextlib.contextmanager
def dong(ma):
    """Món đồ CỬ ĐỘNG được lúc quay (ghế xoay, xe đẩy, cánh cửa dựng quanh bản lề): bọc quanh đúng một lời gọi dựng đồ. ma = mã a-z0-9_.

    with dong("ghe"): ghe_cat_toc((-.35, 1.12, 0), 180)
    Trục xoay = điểm loc của món đồ. Shot cho nó xoay/dời bằng <FilmSet move={{ghe: {rotz: …}}} />. Đồ đứng yên thì đừng bọc (đẹp hơn: có ánh sáng dội nướng sẵn).
    Đồ chỉ hiện ở vài shot (đoàn tàu, xe chạy ngang) thì dựng ở chỗ khuất rồi chụp thử lúc đã dời bằng goc 5 phần tử trong xong(...)."""
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,19}", ma) or any(g.get("dong") == ma for g in NHOM):
        raise SystemExit(f"dong({ma!r}): mã phải là a-z, 0-9, _ và không trùng")
    n = len(NHOM)
    yield
    moi = NHOM[n:]
    if len(moi) != 1 or not moi[0]["objs"]:
        raise SystemExit(f"dong({ma!r}) phải bọc đúng MỘT món đồ (một khoi), đang có {len(moi)}")
    if any(o.get("guong") for o in moi[0]["objs"]):
        raise SystemExit(f"dong({ma!r}): đồ cử động không được có tam_guong (gương phải đứng yên)")
    moi[0]["dong"] = ma
    for o in moi[0]["objs"]:
        o["dong"] = ma


# ---------------------------------------------------------------- kiến trúc
def lo(tuong, a, b, z0, z1):
    """Ô cửa trên tường "sau" (+Y) | "truoc" (-Y) | "trai" (-X) | "phai" (+X): từ a đến b (theo x hoặc y), cao z0–z1."""
    return {"tuong": tuong, "a": a, "b": b, "z0": z0, "z1": z1}


def _p(t, u, d, z):
    """Điểm trong hệ của một bức tường: u dọc tường, d = khoảng cách ra NGOÀI phòng (âm = vào trong), z cao."""
    q = PHONG
    return {"sau": (u, q["y1"] + d, z), "truoc": (u, q["y0"] - d, z), "trai": (q["x0"] - d, u, z), "phai": (q["x1"] + d, u, z)}[t]


def hop_tuong(name, t, u0, u1, d0, d1, z0, z1, mat, bevel=.004):
    """Hộp bám theo tường t: u dọc tường, d ra ngoài (âm = trong phòng). Dùng cho khung, phào, ốp, kệ âm tường."""
    a, b = _p(t, u0, d0, z0), _p(t, u1, d1, z1)
    return box(name, [min(x, y) for x, y in zip(a, b)], [max(x, y) for x, y in zip(a, b)], mat, bevel)


def phong(x0, x1, y0, y1, h, cua=(), tuong="tuong", san="san", tran="tran", day=.2, mat_tuong=None, len_chan=None, phao=None):
    """Căn phòng: sàn phẳng z=0, bốn tường có chừa ô cửa (danh sách lo(...)), trần. Máy quay ở TRONG phòng, phía -Y.

    mat_tuong={"sau": "gach_op"}: vật liệu riêng từng tường. len_chan=(vật liệu, cao), phao=(vật liệu, cao): chạy quanh phòng.
    Mỗi ô cửa phải có gì đó phía ngoài: pho_doi_dien(), hanh_lang() — nếu không sẽ thấy khoảng trống."""
    PHONG.clear()
    PHONG.update(x0=x0, x1=x1, y0=y0, y1=y1, h=h, cua=list(cua), day=day, san=san, tuong=tuong, tran=tran)
    obj("San", [(x0 - day, y0 - day, 0), (x1 + day, y0 - day, 0), (x1 + day, y1 + day, 0), (x0 - day, y1 + day, 0)], [(0, 1, 2, 3)], san, smooth=False)
    box("Tran", (x0 - day, y0 - day, h), (x1 + day, y1 + day, h + .15), tran, 0)
    for t in ("sau", "truoc", "trai", "phai"):
        m = (mat_tuong or {}).get(t, tuong)
        ngang = t in ("sau", "truoc")
        u0, u1 = (x0 - day, x1 + day) if ngang else (y0, y1)
        r0, r1 = (x0, x1) if ngang else (y0, y1)
        W = lambda a, b, z0, z1: b - a > 1e-4 and z1 - z0 > 1e-4 and hop_tuong("Tuong_" + t, t, a, b, 0, day, z0, z1, m, 0)  # noqa: E731
        u = u0
        for c in sorted((c for c in cua if c["tuong"] == t), key=lambda c: c["a"]):
            W(u, c["a"], 0, h)
            W(c["a"], c["b"], 0, c["z0"])
            W(c["a"], c["b"], c["z1"], h)
            u = c["b"]
        W(u, u1, 0, h)
        for spec, z in ((len_chan, 0), (phao, None)):
            if not spec:
                continue
            z0 = h - spec[1] if z is None else 0
            u = r0
            for c in sorted((c for c in cua if c["tuong"] == t and c["z0"] < z0 + spec[1] and c["z1"] > z0), key=lambda c: c["a"]):
                hop_tuong("Len", t, u, c["a"], -.014, 0, z0, z0 + spec[1], spec[0], .003)
                u = c["b"]
            hop_tuong("Len", t, u, r1, -.014, 0, z0, z0 + spec[1], spec[0], .003)


def ngoai_troi(x0, x1, y0, y1, san="san", cao=9.0):
    """Khoảng NGOÀI TRỜI thay cho phong(): chỉ có mặt nền phẳng z=0, không tường không trần. x0–x1 × y0–y1 = chỗ người và máy quay hoạt động (ngõ: 14–18 m × 4.5–6 m).
    Phải tự quây kín bốn phía bằng nha_ong(...) của ngo_pho (hai dãy nhà + hai đầu ngõ), nền phía ngoài bằng tấm "ngo_xa". Nắng: nang(None, huong=...)."""
    PHONG.clear()
    PHONG.update(x0=x0, x1=x1, y0=y0, y1=y1, h=cao, cua=[], day=0.0, san=san, tuong="", tran="", ngoai=True)
    obj("San", [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0), (x0, y1, 0)], [(0, 1, 2, 3)], san, smooth=False)


def khung_cua(c, mat, rong=.06, nho=.02, d=None):
    """Khung bao quanh một ô cửa, nhô vào phòng `nho` mét."""
    t, a, b, z0, z1 = c["tuong"], c["a"], c["b"], c["z0"], c["z1"]
    d = PHONG["day"] if d is None else d
    for q in ((a, a + rong, z0, z1), (b - rong, b, z0, z1), (a, b, z1 - rong, z1)) + (((a, b, z0, z0 + rong * .7),) if z0 > .05 else ()):
        hop_tuong("Khung_cua", t, q[0], q[1], -nho, d + .01, q[2], q[3], mat)


def cua_so(c, kieu="hoa_sat", khung="khung", sat="sat", so_song=11, bau="da"):
    """Cửa sổ trong ô c (không kính). kieu: "hoa_sat" (song sắt + hoa sắt tròn, nhà cũ), "chuong_cop" (lồng sắt nhô ra ngoài, khu tập
    thể), "nhom" (khung nhôm lùa 2 cánh + song inox, nhà mới, chung cư). bau = vật liệu bậu cửa (None: không có)."""
    t, a, b, z0, z1 = c["tuong"], c["a"], c["b"], c["z0"], c["z1"]
    H = lambda n, *q, m=khung, bv=.003: hop_tuong(n, t, *q, m, bv)  # noqa: E731
    T = lambda n, ps, r, m=sat: tube(n, [_p(t, *p) for p in ps], r, m, seg=8)  # noqa: E731
    khung_cua(c, khung, .055, .012)
    if bau:
        H("Bau_cua", a - .06, b + .06, -.07, PHONG["day"], z0 - .03, z0, m=bau)
    r = .055
    if kieu == "nhom":
        mid = (a + b) / 2
        for k, (u0, u1) in enumerate(((a + r, mid + .025), (mid - .025, b - r))):
            d = .06 + .035 * k
            for q in ((u0, u0 + .045, z0 + .04, z1 - r), (u1 - .045, u1, z0 + .04, z1 - r), (u0, u1, z0 + .04, z0 + .085), (u0, u1, z1 - r - .045, z1 - r)):
                H("Canh_nhom", q[0], q[1], d, d + .03, q[2], q[3])
        n = max(3, int((z1 - z0) / .13))
        for i in range(1, n):
            T("Song_inox", [(a, .16, z0 + (z1 - z0) * i / n), (b, .16, z0 + (z1 - z0) * i / n)], .006)
        return
    ra = .55 if kieu == "chuong_cop" else 0
    dd = PHONG["day"] + ra if ra else .09
    for i in range(1, so_song + 1):
        u = a + (b - a) * i / (so_song + 1)
        T("Song_sat", [(u, dd, z0), (u, dd, z1)], .0065)
    if ra:
        n = 5
        for k in range(n + 1):
            z = z0 + (z1 - z0) * k / n
            T("Dai_sat", [(a - .02, PHONG["day"], z), (a - .02, dd, z), (b + .02, dd, z), (b + .02, PHONG["day"], z)], .010 if k in (0, n) else .006)
        for u in (a - .02, b + .02):
            for k in range(1, 4):
                d = PHONG["day"] + ra * k / 4
                T("Song_hong", [(u, d, z0), (u, d, z1)], .0065)
        H("San_long", a - .02, b + .02, PHONG["day"], dd, z0 - .03, z0 - .01, m=sat, bv=0)
    else:
        for z in (z0 + .24, z1 - .24):
            T("Song_ngang", [(a, dd, z), (b, dd, z)], .0065)
        s = (b - a) / (so_song + 1) / 2 - .004
        q = (0, math.pi / 2, 0) if t in ("trai", "phai") else (math.pi / 2, 0, 0)
        for i in range(so_song + 1):
            u = a + (b - a) * (i + .5) / (so_song + 1)
            for z in (z0 + .14, z1 - .14):
                ring("Hoa_sat", s, .0042, sat, _p(t, u, dd, z), q, 20)


def cua_di(c, kieu="go", mat="khung", mo=75, tay="sat", ban_le="a"):
    """Cửa đi trong ô c, bản lề ở mép "a" hoặc "b", mở vào trong `mo` độ (0 = đóng). kieu: "go" (pa-nô), "phang" (cửa gỗ công nghiệp phẳng),
    "sat_xep" (cửa sắt xếp nhà mặt phố, kéo về mép a, mo = % mở)."""
    t, a, b, z1 = c["tuong"], c["a"], c["b"], c["z1"]
    if kieu == "sat_xep":
        w = (b - a) * (1 - mo / 100)
        n = max(6, int((b - a) / .11))
        for i in range(n + 1):
            u = a + .02 + w * i / n
            hop_tuong("Nan_xep", t, u, u + .016, .05, .075, .02, z1 - .03, mat, .002)
        for i in range(n):
            u0, u1 = a + .028 + w * i / n, a + .028 + w * (i + 1) / n
            for k in range(7):
                z = .18 + (z1 - .5) * k / 6
                for z0_, z1_ in ((z, z + .16), (z + .16, z)):
                    tube("Cheo_xep", [_p(t, u0, .048, z0_), _p(t, u1, .048, z1_)], .004, mat, seg=6)
        for z in (.012, z1 - .02):
            hop_tuong("Ray", t, a, b, .03, .10, z - .012, z + .012, tay, .002)
        return
    khung_cua(c, mat, .055, .02)
    w = b - a - .115
    with khoi("cánh cửa", chan=True):
        ob = [box("Canh", (0, 0, .012), (w, .04, z1 - .06), mat, .003)]
        if kieu == "go":
            for x0, x1 in ((.09, w / 2 - .035), (w / 2 + .035, w - .09)):
                for z0_, z1_ in ((.14, .72), (.84, 1.44), (1.56, z1 - .19)):
                    ob.append(box("Pano", (x0, -.008, z0_), (x1, .048, z1_), mat, .012))
        for s in (-1, 1):
            ob.append(tube("Tay_nam", [(w - .07, .02 + s * .02, 1.0), (w - .07, .02 + s * .065, 1.0), (w - .18, .02 + s * .065, 1.0)], .009, tay, seg=10))
        dau = 1 if ban_le == "a" else -1  # cánh dựng dọc +X, xoay quanh bản lề
        u = a + .057 if dau > 0 else b - .057
        P = V(_p(t, u, -.022, 0))
        doc = V(_p(t, 1, 0, 0)) - V(_p(t, 0, 0, 0))
        trong = V(_p(t, 0, -1, 0)) - V(_p(t, 0, 0, 0))
        th = math.radians(mo)
        huong = doc * dau * math.cos(th) + trong * math.sin(th)
        M = Matrix.Translation(P) @ Matrix.Rotation(math.atan2(huong.y, huong.x), 4, "Z")
        for o in ob:
            o.matrix_basis = M @ o.matrix_basis


def hanh_lang(c, sau=1.4, tuong=None, san="hanh_lang", rong=.5):
    """Khoang tối phía sau một ô cửa đi (hành lang, cầu thang, phòng bên) để không thấy khoảng trống. san = vật liệu sàn hành lang
    (KHÔNG dùng vật liệu sàn phòng)."""
    t, a, b, d, h = c["tuong"], c["a"] - rong, c["b"] + rong, PHONG["day"], PHONG["h"]
    m = tuong or PHONG["tuong"]
    hop_tuong("HL_san", t, a, b, d, d + sau, -.05, -.004, san, 0)
    hop_tuong("HL_tran", t, a, b, d, d + sau, h, h + .1, m, 0)
    hop_tuong("HL_sau", t, a, b, d + sau, d + sau + .1, -.05, h + .1, m, 0)
    for u in (a - .1, b):
        hop_tuong("HL_ben", t, u, u + .1, d, d + sau + .1, -.05, h + .1, m, 0)


def rem(c, mat="rem", mo=.55, du=.18, cham=None, thanh="sat", nep=9):
    """Rèm vải hai cánh treo trước cửa sổ c, vén mở `mo` (0 kín … 1 dạt hẳn). cham = cao độ mép dưới (mặc định dưới bậu 15 cm)."""
    t, a, b, z1 = c["tuong"], c["a"] - du, c["b"] + du, c["z1"] + .12
    z0 = max(.03, c["z0"] - .15) if cham is None else cham
    w = (b - a) / 2 * (1 - mo * .78)
    with khoi("rèm", treo=True, chan=False):
        tube("Thanh_rem", [_p(t, a - .06, -.135, z1), _p(t, b + .06, -.135, z1)], .012, thanh)
        for u in (a - .06, b + .06):
            goi("Num_rem", (.05, .05, .05), thanh, _p(t, u, -.135, z1), vuong=2)
        for s in (-1, 1):
            nu, nz, vs, fs = nep * 10, 14, [], []
            for k in range(nz + 1):
                f = k / nz
                for i in range(nu + 1):
                    q = i / nu
                    bien = .030 * (1 + .35 * math.sin(q * 11 + s)) * (.75 + .45 * f)
                    u = (a + w * q if s < 0 else b - w * q) + .012 * f * math.sin(q * 7)
                    vs.append(_p(t, u, -.135 - bien * math.sin(q * nep * 2 * math.pi), z1 - .012 - (z1 - z0) * f))
            for k in range(nz):
                for i in range(nu):
                    p = k * (nu + 1) + i
                    fs.append((p, p + 1, p + nu + 2, p + nu + 1))
            obj("Rem", vs, fs, mat, sharp=3)


def pho_doi_dien(t="sau", xa=6.0, tang=0, mau=((.62, .47, .20), (.58, .54, .44), (.40, .50, .45), (.60, .40, .30)), rong=16, cay=True, seed=5):
    """Dãy nhà ống đối diện nhìn qua cửa: mặt tiền vàng/kem, ban công, chuồng cọp, điều hoà, cây, dây điện, mặt đường. t = tường có cửa,
    xa = cách tường (m), tang = phòng ở tầng mấy (0 = tầng trệt). Tự tạo vật liệu pho_*. Nhà nào chắn đường nắng của nang() thì tự thấp xuống."""
    DEN.setdefault("pho", []).append((t, xa, tang, mau, rong, cay, seed))  # dựng trong xong(), khi đã biết hướng nắng


def _tran_nang(t, u0, u1, d):
    """Độ cao thấp nhất của chùm nắng (qua ô cửa của nang) khi đi ngang dải u0–u1 cách tường t một khoảng d; không đi qua = vô cực."""
    c = DEN.get("sun_cua")
    if not c or c.get("tuong") != t or DEN["sun_manh"] < 1.6:  # đêm, trời mù: không có vệt nắng nào để giữ
        return 1e9
    o = V(_p(t, 0, 0, 0))
    U, N, h = V(_p(t, 1, 0, 0)) - o, V(_p(t, 0, 1, 0)) - o, V(DEN["sun_dir"])
    if h.dot(N) > -.05:
        return 1e9
    k = d / -h.dot(N)
    us = sorted(q - k * h.dot(U) for q in (c["a"], c["b"]))
    return c["z0"] - k * h.z if us[0] < u1 and us[1] > u0 else 1e9


def _pho(t, xa, tang, mau, rong, cay, seed):
    r = random.Random(seed)
    for i, c in enumerate(mau):
        if f"pho_{i}" not in MAT:
            son_tuong(f"pho_{i}", c, loang=.6, am=.6, nham=.9)
    for n, a in (("pho_duong", dict(c=(.16, .155, .15), r=.85, var=.2)), ("pho_kinh", dict(c=(.05, .07, .08), r=.12, var=.05)), ("pho_sat", dict(c=(.05, .06, .06), r=.6)),
                 ("pho_khung", dict(c=(.09, .20, .17), r=.55)), ("pho_mai", dict(c=(.30, .10, .06), r=.8)), ("pho_la", dict(c=(.06, .17, .03), r=.5, var=.3, scale=6)),
                 ("pho_dieu_hoa", dict(c=(.62, .62, .58), r=.5))):
        if n not in MAT:
            pbr(n, a.pop("c"), **a)
    z = -3.3 * tang
    giua = 0 if t in ("sau", "truoc") else (PHONG["y0"] + PHONG["y1"]) / 2
    H = lambda n, u0, u1, d0, d1, z0, z1, m: hop_tuong(n, t, u0, u1, d0, d1, z0, z1, m, 0)  # noqa: E731
    H("Duong", giua - rong, giua + rong, PHONG["day"] + .02, xa + 3, z - .1, z - .02, "pho_duong")
    u, k = giua - rong / 2, 0
    while u < giua + rong / 2:
        w, n = r.uniform(3.0, 4.4), r.choice((3, 4, 4, 5))
        m, dd = f"pho_{k % len(mau)}", xa + r.uniform(-.15, .25)
        n = min(n, max(0, int((_tran_nang(t, u, u + w, dd - .8) - z - .3) / 3.4)))
        if not n:  # nắng thấp quá: chỗ này là bức tường rào thấp
            H("Rao", u, u + w - .02, dd, dd + .15, z - .1, min(z + 2.0, max(z + .6, _tran_nang(t, u, u + w, dd - .8) - .1)), m)
        H("Nha", u, u + w - .02, dd, dd + 2, z - .1, z + 3.4 * n, m)
        H("Mai", u - .05, u + w + .03, dd - .25, dd + 2, z + 3.4 * n, z + 3.4 * n + .14, "pho_mai")
        for f in range(n):
            zf = z + 3.4 * f
            cw = w * .62 if f else w * .8
            c0 = u + (w - cw) / 2
            H("Kinh", c0, c0 + cw, dd - .02, dd, zf + (.75 if f else .05), zf + 2.55, "pho_kinh")
            for q in range(4):
                H("Khung", c0 + cw * q / 3 - .03, c0 + cw * q / 3 + .03, dd - .06, dd, zf + (.75 if f else .05), zf + 2.55, "pho_khung")
            H("Khung", c0 - .03, c0 + cw + .03, dd - .06, dd, zf + 2.5, zf + 2.6, "pho_khung")
            if f:
                H("Ban_cong", u + .15, u + w - .17, dd - .75, dd, zf - .06, zf + .06, m)
                nn = int((w - .4) / .13)
                cop = r.random() < .45
                for q in range(nn + 1):
                    x = u + .18 + (w - .4) * q / nn
                    H("Lan_can", x - .008, x + .008, dd - .74, dd - .72, zf + .06, zf + (2.5 if cop else .95), "pho_sat")
                H("Tay_vin", u + .15, u + w - .17, dd - .76, dd - .70, zf + .93, zf + .98, "pho_sat")
                if r.random() < .6:
                    x = u + w * r.uniform(.6, .8)
                    H("Dieu_hoa", x, x + .75, dd - .35, dd, zf + 2.62, zf + 3.12, "pho_dieu_hoa")
                if cay:
                    vs, fs = [], []
                    for _ in range(170):
                        a, b = leafmesh(r.uniform(.08, .17), .03, r.uniform(.2, 1))
                        R = Euler((r.uniform(-1, 1), r.uniform(-1.3, .5), r.uniform(0, 6.28))).to_matrix()
                        p = V(_p(t, u + .3 + r.random() * (w - .7), dd - .68 + r.uniform(-.1, .1), zf + .15 + r.random() * .75))
                        o = len(vs)
                        vs += [p + R @ V(v) for v in a]
                        fs += [tuple(i + o for i in q) for q in b]
                    obj("Cay_ban_cong", vs, fs, "pho_la", sharp=3)
        u += w
        k += 1
    for q in range(5):  # dây điện võng ngang phố
        zz = z + 5.2 + .13 * q
        tube("Day_dien", [_p(t, giua - rong / 2 + rong * i / 12, xa - 1.6 + .05 * q, zz - .5 * (1 - (i / 6 - 1) ** 2)) for i in range(13)], .012, "pho_sat", seg=5)


# ---------------------------------------------------------------- đèn
def _den(ten, o, area=False, gloss=False, baked=False, nguoi=False):
    for k, v in (("area", area), ("gloss", gloss), ("baked", baked), ("points", nguoi)):
        if v:
            DEN[k].append(o.name)
    return o


def troi(mau=(.50, .68, .90), manh=1.6):
    """Ánh sáng bầu trời lọt qua cửa. Hà Nội mù: (.72,.78,.84) manh 1.4; ban đêm: (.03,.045,.09) manh .35."""
    wd = bpy.data.worlds.new("W_phim")
    bpy.context.scene.world = wd
    bg = next(n for n in wd.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs[0].default_value, bg.inputs[1].default_value = (*mau, 1), manh


def nang(cua, huong=(.25, -.72, -.64), manh=7.5, mau=(1, .80, .56), mem=.011):
    """Mặt trời (bắt buộc gọi đúng 1 lần). huong = chiều tia nắng ĐI (z âm); phải đi VÀO phòng qua ô `cua`. Trời mù/nồm: manh .5–1.5,
    mem .15; ban đêm: manh .02. Ngoài trời (ngoai_troi): cua=None, huong chếch theo ngõ, vd. (-.45, .5, -.8) cho nắng rọi lên mặt tiền dãy "sau"."""
    h = V(huong).normalized()
    o = light("Nang", "SUN", (0, 0, 6), manh, mau, angle=mem)
    o.rotation_euler = h.to_track_quat("-Z", "Y").to_euler()
    DEN.update(sun="Nang", sun_cua=cua or ({"ngoai": True} if PHONG.get("ngoai") else None), sun_dir=tuple(h), sun_manh=manh)
    return o


def cua_sang(c, manh=40, mau=(.72, .86, 1), ngang=0.0, xuong=.35, ten=None):
    """Ánh trời hắt vào qua ô cửa c: đèn diện tích to bằng cửa đặt ngay ngoài cửa. ngang/xuong = độ nghiêng của hướng rọi."""
    t, u, z = c["tuong"], (c["a"] + c["b"]) / 2, (c["z0"] + c["z1"]) / 2
    p = V(_p(t, u, PHONG["day"] + .12, z))
    to = V(_p(t, u + ngang * 2, -2, z - xuong * 2))
    o = light(ten or f"Cua_sang_{len(DEN['area'])}", "AREA", p, manh, mau, (c["b"] - c["a"], c["z1"] - c["z0"]), to)
    o.visible_camera = False
    return _den(ten, o, area=True, gloss=True)


def den_phu(ten, loc, huong, manh=25, mau=(1, .82, .64), co=(2.2, 1.0), bong=False):
    """Đèn phụ mềm vô hình (softbox) làm sáng vùng tối; huong = điểm rọi tới. bong=True: thấy phản chiếu trên đồ bóng."""
    o = light(ten, "AREA", loc, manh, mau, co, huong)
    o.visible_camera, o.visible_glossy = False, bong
    return _den(ten, o, area=True, gloss=bong)


def den_nguoi(loc, huong, manh=16, mau=(1, .86, .70), co=(.7, .7)):
    """Đèn chính của nhân vật (bắt buộc 1): lúc quay tự dời theo keyAt. Đặt chếch trước mặt, cao 1.7–2 m; huong = ngực nhân vật chính."""
    o = light("Key_nguoi", "AREA", loc, manh, mau, co, huong)
    o.visible_camera = False
    DEN["key"] = {"light": "Key_nguoi", "target": [round(x, 3) for x in huong]}
    return _den("Key_nguoi", o, area=True, gloss=True)


def den_bong(ten, loc, manh=9, mau=(1, .62, .32), mat="bong_den", R=.03, nguoi=True):
    """Bóng đèn tròn phát sáng thật + nguồn sáng nướng sẵn. mat phải là emis(...)."""
    lathe("Bong_" + ten, [(0, -R), (R * .7, -R * .7), (R, 0), (R * .7, R * .7), (R * .35, R * 1.2), (0, R * 1.2)], mat, loc, seg=24)
    return _den(ten, light(ten, "POINT", loc, manh, mau, shadow_soft_size=R), baked=True, nguoi=nguoi)


def den_tuyp(ten, loc, dai=1.2, truc="x", manh=30, mau=(.88, .95, 1), mat="tuyp", mang="nhua_trang"):
    """Đèn tuýp LED trắng, máng gắn trần/tường, quay xuống. loc = tâm bóng."""
    x, y, z = loc
    q = (dai / 2, .016, .016) if truc == "x" else (.016, dai / 2, .016)
    box("Mang_tuyp", (x - q[0] - .02, y - q[1] - .012, z + .016), (x + q[0] + .02, y + q[1] + .012, z + .055), mang, .004)
    box("Tuyp_" + ten, (x - q[0], y - q[1], z - .014), (x + q[0], y + q[1], z + .016), mat, .006)
    o = light(ten, "AREA", (x, y, z - .02), manh, mau, (dai, .04) if truc == "x" else (.04, dai))
    o.visible_camera = o.visible_glossy = False
    return _den(ten, o, baked=True)


def hat(ten, loc, huong, manh=3, mau=(1, .82, .62), co=(1.5, .2)):
    """Ánh sáng nhỏ nướng sẵn (gầm bàn, hốc tủ, ánh màn hình TV…); không tính vào hạn mức 5 đèn lớn."""
    o = light(ten, "AREA", loc, manh, mau, co, huong)
    o.visible_camera = o.visible_glossy = False
    return _den(ten, o, baked=True)


def tia_nang(c, khe=1, manh=.022, day_duoi=0.0):
    """Vệt nắng nhìn thấy trong không khí từ ô cửa c theo hướng nang(); khe = số khe giữa các song (1–12)."""
    if "beam" not in MAT:
        m, nt, o = new("beam")
        e = nd(nt, "ShaderNodeEmission", {"Color": (1, .80, .52, 1)})
        nt.links.new(e.outputs[0], o.inputs["Volume"])
    next(x for x in MAT["beam"].node_tree.nodes if x.type == "EMISSION").inputs["Strength"].default_value = manh
    S = V(DEN["sun_dir"])
    t, w = c["tuong"], c["b"] - c["a"]
    for i in range(khe):
        a, b = c["a"] + w * i / khe + .008, c["a"] + w * (i + 1) / khe - .008
        z0, z1 = max(c["z0"], day_duoi) + .02, c["z1"] - .055
        top = [V(_p(t, *q)) for q in ((a, 0, z0), (b, 0, z0), (b, 0, z1), (a, 0, z1))]
        bot = [p + S * ((p.z - .002) / -S.z) for p in top]
        o = obj("Tia_nang", top + bot, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], "beam", smooth=False)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(o.data)
        bm.free()
        o.visible_shadow = o.visible_diffuse = o.visible_glossy = False


def bui_nang(c, n=200):
    """Hạt bụi lơ lửng trong vệt nắng của ô cửa c."""
    if "dust" not in MAT:
        emis("dust", (1, .80, .52), 5.5)
    S, t, vs, fs = V(DEN["sun_dir"]), c["tuong"], [], []
    for _ in range(n):
        p = V(_p(t, rnd.uniform(c["a"], c["b"]), 0, rnd.uniform(c["z0"], c["z1"])))
        p = p + S * rnd.uniform(.3, max(.4, (p.z - .05) / -S.z))
        r, q = rnd.uniform(.0003, .0008), len(vs)
        vs += [p + V(d) * r for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
        fs += [tuple(q + j for j in f) for f in ((0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5))]
    o = obj("Bui_nang", vs, fs, "dust", smooth=False)
    o.visible_shadow = o.visible_diffuse = False


def hoi_nuoc(loc, rong=.16, cao=.6):
    """Hơi nước bốc lên từ nồi, bát, ấm (tự chuyển động khi quay)."""
    if "steam" not in MAT:
        steam_mat()
    for k in range(2):
        w, h = rong * (1 - .15 * k), cao * (1 - .15 * k)
        o = obj("Hoi_nuoc", [(-w * .7, 0, 0), (w * .7, 0, 0), (w * 1.5, 0, h), (-w * 1.3, 0, h)], [(0, 1, 2, 3)], "steam",
                (loc[0], loc[1] + .05 * k, loc[2]), (0, 0, .5 * k), smooth=False, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
        o.visible_shadow = o.visible_diffuse = o.visible_glossy = False


# ---------------------------------------------------------------- kết thúc: tính set.json
def hop_bao(objs):
    """(min, max) theo toạ độ thế giới của một nhóm vật."""
    bpy.context.view_layer.update()
    p = np.array([(o.matrix_world @ V(c))[:] for o in objs if o.type != "LIGHT" for c in o.bound_box])
    return p.min(0), p.max(0)


def cho(at, huong=0, ngoi=None, ghi=""):
    """Một chỗ cho nhân vật: at = (x, y) mét; huong = độ, 0 = quay mặt về máy quay (-Y), 90 = quay sang phải (+X), 180 = quay lưng;
    ngoi = cao mặt ghế (m) nếu ngồi; ghi = chỗ này để làm gì."""
    return {"at": at, "huong": huong, "ngoi": ngoi, "ghi": ghi}


def xong(ten, mo_ta, cho, may=None, ghi_may="", goc=None):
    """Gọi CUỐI build(): tính set.json. ten/mo_ta tiếng Việt (mo_ta: nơi nào, giờ nào, có đồ gì). cho = {"giua": cho((x, y), …), …}, ít nhất 4 chỗ.
    may = {"x": (…), "y": (…), "z": (…)} vùng máy quay (mét), bỏ trống thì tự tính. goc = [(tên, mắt, nhìn, lens)…] góc xem thử thêm;
    muốn chụp thử lúc đồ cử động đã dời thì thêm phần tử thứ 5: ("tau_qua", mắt, nhìn, 24, {"tau": {"at": (7, 0, 0), "rotz": 90}}) (at = mét, chỗ mới của điểm loc)."""
    global CFG_OUT
    for a in DEN.pop("pho", []):
        _pho(*a)
    q, r3 = PHONG, lambda v: [round(float(x), 3) for x in v]
    x0, x1, y0, y1, h = q["x0"], q["x1"], q["y0"], q["y1"], q["h"]
    solids = []
    for g in NHOM:
        if not g["chan"] or not g["objs"]:
            continue
        a, b = hop_bao(g["objs"])
        a, b = np.maximum(a, (x0, y0, 0)), np.minimum(b, (x1, y1, h))
        if (b - a).min() > .004 and b[2] > .08:
            solids.append({"name": g["ten"], "min": r3(a), "max": r3(b), **({"dong": g["dong"]} if g.get("dong") else {})})
    mirrors = {}
    bpy.context.view_layer.update()
    for g in NHOM:
        for o in g["objs"]:
            if o.get("guong"):
                M = o.matrix_world
                mirrors[f"guong{len(mirrors) + 1}"] = {"name": g["ten"], "at": r3(M @ V((0, 0, 0))), "n": [round(float(x), 5) for x in (M.to_3x3() @ V((0, -1, 0))).normalized()],
                                                      "w": round(o["co"][0], 3), "h": round(o["co"][1], 3)}
    if lac := [o.name for o in COL.objects if o.get("guong") and not any(o in g["objs"] for g in NHOM)]:
        raise SystemExit(f"tam_guong phải nằm trong một khoi(...): {lac}")
    may = may or {}
    cam = {k: [round(v * 3, 2) for v in may.get(k, d)] for k, d in (("x", (x0 + .25, x1 - .25)), ("y", (y0 + .15, y1 - .85)), ("z", (.2, min(h - .25, 5.0))))}
    c = DEN["sun_cua"]
    if not c or not DEN["key"]:
        raise SystemExit("thiếu nang(...) hoặc den_nguoi(...): mỗi bối cảnh cần đúng một mặt trời và một đèn nhân vật")
    ngoai = q.get("ngoai", False)
    n = [max(3, min(8, round((b - a) / d))) for a, b, d in ((x0, x1, 1.05), (y0, y1, .9), (0, 2.6, .65))]
    dung = {s.material.name[2:] for o in COL.objects if o.type in ("MESH", "FONT", "CURVE") for s in o.material_slots if s.material}
    phat = [k for k, m in MAT.items() if k in dung and k not in EMIS_PHU and not any(z.type == "BSDF_PRINCIPLED" for z in m.node_tree.nodes)]
    CFG_OUT = {
        "title": ten, "about": mo_ta, "unit": 3, "collection": COL.name,
        "prefix": {"beam": "Tia_nang", "dust": "Bui_nang", "steam": "Hoi_nuoc"},
        "emis": ["K_" + k for k in phat], "floorMat": "K_" + q["san"],
        **({"ngoai": True} if ngoai else {}),
        "texScale": {**({} if ngoai else {"K_" + q["tuong"]: .55, "K_" + q["tran"]: .3}), **{"K_" + k: .4 for k in dung if k.startswith("pho_")},
                     **{"K_" + k: v for k, v in {"voi_vang": .6, "voi_kem": .6, "voi_hong": .6, "voi_xanh": .6, "voi_ngoc": .6, "voi_xi": .6, "ngo_xa": .35, "khuat": .08, "toi": .2, "la": .5, "la_dam": .5}.items()
                        if ngoai and k in dung}},
        "bounds": [r3((x0, y0, 0)), r3((x1, y1, h))],
        "area": DEN["area"], "gloss": DEN["gloss"], "sun": DEN["sun"], "baked": DEN["baked"], "pointOnPeople": DEN["points"][:4],
        # ngoài trời: bản đồ bóng nét phủ đoạn giữa ngõ, bản xa phủ cả ngõ; lùi đủ xa để nhà cao phía nắng vẫn đổ bóng
        "sunNear": {"c": r3(((x0 + x1) / 2, (y0 + y1) / 2, 1.2)), "r": 4.8, "d": 30} if ngoai else {"c": r3(_p(c["tuong"], (c["a"] + c["b"]) / 2, 0, (c["z0"] + c["z1"]) / 2)), "r": round(max(c["b"] - c["a"], c["z1"] - c["z0"]) / 2 + .12, 3), "d": 4},
        "sunFar": {"c": r3(((x0 + x1) / 2, (y0 + y1) / 2, h / 2)), "r": round(math.dist((x0, y0, 0), (x1, y1, h)) / 2 + 1.5, 2), "d": 30 if ngoai else 9},
        "pano": r3(((x0 + x1) / 2, (y0 + y1) / 2 - .2, 1.0)),
        "probes": {"min": r3((x0 + .3, y0 + .25, .12)), "max": r3((x1 - .3, y1 - .4, min(2.1, h - .4))), "n": n},
        "view": {"min": [round(cam[k][0] / 3, 2) for k in "xyz"], "max": [round(cam[k][1] / 3, 2) for k in "xyz"], "n": [4, 4, 2]},
        "key": DEN["key"], "solids": solids,
        "movers": {g["dong"]: {"name": g["ten"], "at": r3(g["loc"]), "rotz": g["yaw"]} for g in NHOM if g.get("dong")},
        **({"mirrors": mirrors} if mirrors else {}),
        "spots": {k: {"at": [round(v["at"][0] * 3, 2), round(v["at"][1] * 3, 2)], "rotz": v["huong"], **({"sit": round(v["ngoi"] * 3, 2)} if v["ngoi"] else {}), "note": v["ghi"]}
                  for k, v in cho.items()},
        "cam": {**cam, "note": ghi_may or ("ngoài trời: máy quay ở trong lòng ngõ" if ngoai else "máy quay phải ở trong phòng")},
        "goc": [[g[0], list(g[1]), list(g[2]), g[3], *g[4:5]] for g in goc or []],
    }
    return CFG_OUT
