"""Vietnamese kitchen set, built procedurally. Back wall +Y, courtyard door at -X, sun through the barred window."""
import bpy, bmesh, math, random
from mathutils import Vector as V, Euler
from bo_do import *   # vật liệu, khối hình, đồ lặt vặt dùng chung (film/tools/bo_do.py)
import bo_do
SUN=V((.25,-.72,-.64)).normalized(); YB=1.70; WX0,WX1,WZ0,WZ1=-1.50,.20,1.20,2.25; CH=.84
def all_mats():
    tiled_floor(); white_tiles(); lime_wall(); weave('bamboo',(.62,.42,.18),(.16,.085,.03),70,22); weave('bambood',(.40,.23,.09),(.07,.035,.015),46,14)
    pbr('concrete',(.36,.34,.30),.7,bump=.002,var=.2); pbr('ceil',(.42,.40,.34),.9,var=.15); pbr('wood',(.27,.125,.05),.42,var=.28,scale=5,stretch=(1,1,9),bump=.0006,bscale=30); pbr('woodx',(.33,.17,.07),.45,var=.28,scale=5,stretch=(9,9,1),bump=.0006,bscale=30)
    pbr('chop',(.46,.27,.12),.55,var=.25,scale=14,bump=.001); pbr('paintblue',(.055,.19,.24),.45,var=.2,scale=10,bump=.0008); pbr('iron',(.035,.05,.05),.5,.3,var=.3,scale=30,bump=.0004,bscale=120)
    pbr('alu',(.72,.72,.70),.30,1,var=.10,scale=20,rvar=.2,bump=.0003,bscale=25); pbr('steel',(.62,.62,.62),.18,1,var=.05,rvar=.1); pbr('soot',(.03,.028,.026),.6,.4,var=.3,scale=20); pbr('black',(.015,.015,.016),.35)
    pbr('redpl',(.60,.022,.014),.30,var=.10,scale=3,sss=.12,coat=.2); pbr('greenpl',(.03,.30,.12),.32,sss=.12); pbr('bluepl',(.02,.14,.42),.32,sss=.1); pbr('pinkpl',(.66,.13,.20),.32,sss=.1)
    pbr('ceramic',(.72,.72,.68),.10,var=.04,coat=.5); pbr('cobalt',(.02,.06,.28),.12,coat=.5); pbr('clay',(.20,.075,.032),.38,var=.3,scale=7,coat=.35,bump=.0015,bscale=18); pbr('terra',(.42,.17,.08),.8,var=.25,bump=.002)
    pbr('gas',(.028,.10,.20),.38,.2,var=.25,scale=12,bump=.0005); pbr('rust',(.20,.08,.035),.8,.3,var=.4,scale=20); pbr('glass',(.95,.97,.95),.03,trans=1,var=0,rvar=0); pbr('sauce',(.16,.035,.006),.05,trans=.6,var=.05,rvar=0,ior=1.36); pbr('paper',(.72,.66,.54),.85,var=.06); pbr('redpaper',(.52,.02,.015),.6)
    pbr('leaf',(.075,.21,.03),.42,var=.25,scale=20,sss=.15); pbr('leaf2',(.12,.30,.045),.42,var=.3,scale=9,sss=.2); pbr('stem',(.20,.36,.10),.45,sss=.2); pbr('straw',(.62,.44,.19),.7,c2=(.20,.11,.04),scale=5,stretch=(16,16,.8),bump=.006,bscale=9); pbr('trunk',(.20,.19,.075),.6,var=.3,scale=9,bump=.002); pbr('banana',(.70,.44,.045),.45,var=.2,scale=25,sss=.15); pbr('chili',(.55,.018,.010),.18,coat=.6); pbr('garlic',(.70,.62,.52),.5,var=.15,scale=30,sss=.25); pbr('onion',(.42,.10,.12),.35,var=.25,scale=20,coat=.2)
    pbr('fish',(.46,.21,.06),.32,var=.4,scale=35,bump=.0012,bscale=90,coat=.4); pbr('sack',(.55,.48,.36),.85,var=.12,bump=.001,bscale=200); pbr('coal',(.03,.028,.027),.9,bump=.003,bscale=60); pbr('palm',(.66,.55,.34),.6,var=.12,scale=20); pbr('yard',(.40,.33,.24),.9,var=.2); pbr('yardwall',(.58,.42,.20),.9,var=.2); pbr('cloth',(.62,.20,.16),.9,var=.1)
    emis('flame',(.10,.32,1),14); emis('bulb',(1,.55,.22),30); emis('redbulb',(1,.06,.02),18); emis('dust',(1,.80,.52),5.5)
def room():
    X0,X1,Y0,Z1=-3.2,3.0,-1.95,2.85; f=obj('San_gach_bong',[(X0-.05,Y0,0),(X1,Y0,0),(X1,YB,0),(X0-.05,YB,0)],[(0,1,2,3)],'floor',smooth=False)
    t=.18; W=lambda n,a,b,m='wall':box(n,a,b,m,0)
    W('Tuong_sau_t',(X0,YB,0),(WX0,YB+t,Z1)); W('Tuong_sau_p',(WX1,YB,0),(X1,YB+t,Z1)); W('Tuong_sau_d',(WX0,YB,0),(WX1,YB+t,WZ0)); W('Tuong_sau_tr',(WX0,YB,WZ1),(WX1,YB+t,Z1))
    W('Tuong_truoc',(X0,Y0-t,0),(X1,Y0,Z1)); W('Tuong_phai',(X1,Y0-t,0),(X1+t,YB+t,Z1)); W('Tran',(X0-t,Y0-t,Z1),(X1+t,YB+t,Z1+.15),'ceil')
    dy0,dy1,dz=-.62,.46,2.12; W('Tuong_cua1',(X0-t,Y0-t,0),(X0,dy0,Z1)); W('Tuong_cua2',(X0-t,dy1,0),(X0,YB+t,Z1)); W('Tuong_cua3',(X0-t,dy0,dz),(X0,dy1,Z1))
    for a,b in(((dy0-.02),(dy0+.05)),((dy1-.05),(dy1+.02))): box('Khung_cua',(X0-t-.01,a,0),(X0+.015,b,dz),'paintblue')
    box('Khung_cua',(X0-t-.01,dy0,dz-.06),(X0+.015,dy1,dz+.02),'paintblue'); box('Nguong',(X0-t,dy0,0),(X0+.02,dy1,.025),'concrete')
    # door leaf opened inward, planks
    for i in range(5): box('Canh_cua',(X0+.03+i*.19,dy1+.02,.03),(X0+.03+i*.19+.183,dy1+.05,dz-.08),'paintblue',.005)
    for z in(.35,1.7): box('Thanh_cua',(X0+.03,dy1-.005,z),(X0+.97,dy1+.02,z+.10),'paintblue',.004)
    # white tile dado
    box('Op_gach',(-2.0,YB-.012,0),(X1,YB,WZ0-.02),'wtile',0); box('Bac_cua_so',(WX0-.05,YB-.05,WZ0-.03),(WX1+.05,YB+t,WZ0),'concrete')
    # window: frame, bars, hoa sat
    y=YB+.07
    for a,b in(((WX0,WZ0),(WX0+.05,WZ1)),((WX1-.05,WZ0),(WX1,WZ1)),((WX0,WZ1-.05),(WX1,WZ1)),((WX0,WZ0),(WX1,WZ0+.04)),(((WX0+WX1)/2-.025,WZ0),((WX0+WX1)/2+.025,WZ1))): box('Khung_cs',(a[0],y-.03,a[1]),(b[0],y+.03,b[1]),'paintblue',.004)
    n=12
    for i in range(1,n):
        if i==n//2: continue
        x=WX0+(WX1-WX0)*i/n; tube('Song_sat',[(x,y,WZ0),(x,y,WZ1)],.006,'iron')
    for z in(WZ0+.22,WZ1-.22): tube('Song_ngang',[(WX0,y,z),(WX1,y,z)],.006,'iron')
    for i in range(n):
        x=WX0+(WX1-WX0)*(i+.5)/n; s=(WX1-WX0)/n/2-.004
        for z in(WZ0+.13,WZ1-.13): ring('Hoa_sat',s,.004,'iron',(x,y,z),(math.pi/2,0,0),20)
    for s,x in((-1,WX0),(1,WX1)):  # shutters outside
        for k in range(4): box('Canh_cs',(x+s*(.02+k*.19) if s>0 else x-.02-k*.19-.18,YB+t+.01,WZ0),(x+.02+k*.19+.18 if s>0 else x-.02-k*.19,YB+t+.04,WZ1),'paintblue')
def counter():
    xs=[-1.95,-.98,.12,1.22,2.95]; y0=YB-.60
    box('Mat_bep',(xs[0]-.05,y0-.03,CH-.07),(xs[-1],YB-.012,CH),'concrete',.008); box('Vien_gach',(xs[0]-.052,y0-.042,CH-.075),(xs[-1],y0-.03,CH-.002),'wtile',.002)
    for x in xs[:-1]: box('Vach',(x-.05,y0,0),(x+.05,YB,CH-.07),'wtile',.003)
    box('Be',(xs[0],y0+.02,0),(xs[-1],YB,.05),'concrete',.004)
    F=.05
    # alcove 1: charcoal stove, honeycomb coal, firewood
    lathe('Bep_than',[(0,0),(.12,0),(.13,.02),(.15,.24),(.155,.26),(.12,.26),(.11,.18),(0,.17)],'terra',(-1.62,1.33,F)); 
    for i in range(6): o=lathe('Than_to_ong',[(0,0),(.058,0),(.06,.004),(.06,.076),(.058,.08),(0,.08)],'coal',(-1.28+.14*(i%2),1.30+.01*i,F+.081*(i//2)),seg=28)
    for i in range(7): tube('Cui',[(-1.85+rnd.uniform(-.01,.01),1.55,F+.33+.035*(i%3)),(-1.08,1.56+.02*(i%2),F+.35+.035*(i%3))],.018,'wood',seg=8)
    # alcove 2: gas cylinder, stacked basins
    lathe('Binh_gas',[(0,0),(.13,0),(.13,.03),(.12,.035),(.15,.07),(.152,.30),(.15,.42),(.12,.50),(.05,.53),(.05,.55),(0,.55)],'gas',(-.72,1.40,F)); 
    c=lathe('Co_binh',[(.095,0),(.10,.0),(.10,.10),(.095,.10)],'gas',(-.72,1.40,F+.50)); lathe('Van',[(0,0),(.025,0),(.025,.03),(.012,.035),(.012,.06),(.022,.065),(.022,.08),(0,.082)],'redpl',(-.72,1.40,F+.55),seg=20)
    tube('Day_gas',[(-.72,1.36,F+.60),(-.60,1.24,F+.60),(-.46,1.20,F+.50),(-.40,1.25,F+.55),(-.40,1.4,CH-.10)],.007,'redpl')
    for i,(m,R) in enumerate((('greenpl',.20),('pinkpl',.19),('bluepl',.175))): lathe('Chau',[(0,.003),(R*.7,0),(R*.75,.01),(R*.98,.12),(R*1.06,.125),(R*1.06,.13),(R*.96,.128),(R*.72,.014),(0,.012)],m,(-.23,1.42,F+.035*i))
    # alcove 3: rice sack, sweet potato basket
    lathe('Bao_gao',[(0,0),(.17,.0),(.21,.06),(.215,.22),(.19,.36),(.13,.42),(.10,.46),(.15,.51),(.10,.49),(0,.47)],'sack',(.42,1.42,F),(0,.05,0),wob=.035); text('Chu_gao','GẠO',.085,'greenpl',(.42,1.196,F+.20),(math.pi/2,0,0)); 
    basket((.90,1.36,F),.21,.17,'bamboo')
    for i in range(16):
        a=rnd.uniform(0,6.28); r=.12*rnd.random()**.5; p=(.90+r*math.cos(a),1.36+r*math.sin(a),F+.10+.035*(i%4)); lathe('Hanh',[(0,-.030),(.015,-.027),(.030,-.008),(.029,.010),(.012,.027),(.004,.040),(0,.042)],'onion' if i%3 else 'garlic',p,(rnd.uniform(-1,1),rnd.uniform(-1,1),0),rnd.uniform(.9,1.3),seg=18)
    # alcove 4: jars and big pots
    lathe('Hu_dua',[(0,0),(.12,0),(.17,.08),(.18,.20),(.13,.33),(.10,.35),(.115,.37),(.10,.38),(0,.38)],'clay',(1.50,1.38,F)); lathe('Nap_hu',[(.13,0),(.13,.012),(.05,.03),(0,.034)],'terra',(1.50,1.38,F+.38)); pot((1.95,1.40,F),.20,.24); pot((2.42,1.4,F),.17,.20)
def stove():
    z=CH; x=-.42; y=1.40; box('Bep_ga',(x-.36,y-.19,z+.018),(x+.36,y+.19,z+.085),'steel',.008); box('Mat_kinh',(x-.355,y-.185,z+.085),(x+.355,y+.185,z+.092),'black',.004)
    for s in(-1,1):
        cx=x+s*.185
        lathe('Hong',[(0,0),(.05,0),(.05,.012),(.035,.02),(0,.02)],'soot',(cx,y,z+.092)); ring('Kieng',.095,.004,'soot',(cx,y,z+.120))
        for k in range(4): a=k*math.pi/2+.78; tube('Chan_kieng',[(cx+.13*math.cos(a),y+.13*math.sin(a),z+.094),(cx+.12*math.cos(a),y+.12*math.sin(a),z+.124),(cx+.05*math.cos(a),y+.05*math.sin(a),z+.124)],.004,'soot')
        lathe('Num_van',[(0,0),(.022,0),(.020,.022),(0,.024)],'black',(cx,y-.19,z+.052),(math.pi/2,0,0),seg=24)
        if s<0:
            for k in range(22): a=k/22*6.283; lathe('Lua',[(.0035,0),(.0045,.006),(.0025,.015),(0,.024)],'flame',(cx+.047*math.cos(a),y+.047*math.sin(a),z+.106),(.5*math.sin(-a),.5*math.cos(a),0),seg=8)
    pot((x-.185,y,z+.126),.125,.135,lid=False)                    # simmering pot (steam)
    lathe('Canh',[(0,0),(.122,0)],'sauce',(x-.185,y,z+.126+.105)); tube('Muoi',[(x-.14,y-.02,z+.17),(x-.06,y-.06,z+.33),(x-.02,y-.08,z+.40)],[.004,.004,.006],'steel')
    lathe('Chao',[(0,0),(.05,.0),(.11,.025),(.16,.075),(.163,.078),(.158,.078),(.10,.03),(0,.006)],'soot',(x+.185,y,z+.122)); tube('Can_chao',[(x+.30,y-.09,z+.195),(x+.42,y-.18,z+.235)],[.009,.013],'wood')
def fried_fish(loc,yaw):
    x,y,z=loc; lathe('Dia',[(0,.006),(.07,.006),(.07,0),(.08,0),(.09,.008),(.145,.022),(.146,.025),(.09,.013),(0,.012)],'ceramic',loc,sc=(1.25,.85,1)); 
    vs=[];fs=[];n=14;seg=16
    for i in range(n):
        t=i/(n-1); h=.040*math.sin(math.pi*min(1,t*.86+.07))**.8*(1 if t<.86 else 1); w=.014*math.sin(math.pi*min(1,t*.88+.08)); 
        for j in range(seg): a=2*math.pi*j/seg; vs.append((-.125+.21*t,h*math.cos(a),.026+w*math.sin(a)))
    for i in range(n-1):
        for j in range(seg): k=(j+1)%seg; fs.append((i*seg+j,i*seg+k,(i+1)*seg+k,(i+1)*seg+j))
    fs+=[tuple(range(seg)),tuple(range((n-1)*seg,n*seg))]; o=len(vs); vs+=[(.075,0,.026),(.135,.045,.030),(.115,0,.027),(.135,-.045,.030)]; fs+=[(o,o+1,o+2),(o,o+2,o+3)]
    obj('Ca_ran',vs,fs,'fish',loc,(0,0,yaw))
    for i in range(5): a,b=leafmesh(.05,.012,.3); obj('Rau_thom',a,b,'leaf2',(x+rnd.uniform(-.13,.13),y-.05+rnd.uniform(-.02,.02),z+.03),(rnd.uniform(-.4,.4),-.3,rnd.uniform(0,6)),sharp=3)
    for i in range(3): chili((x-.09+.05*i,y+.055,z+.030),(0,0,rnd.uniform(-1,1)))
def counter_props():
    z=CH; stove(); fried_fish((.22,1.24,z),.25)
    # sauce bottles
    for i,(dx,h) in enumerate(((.02,.27),(.11,.24))):
        p=(.52+dx,1.52,z); pr=[(0,.002),(.030,0),(.034,.006),(.034,h*.62),(.028,h*.72),(.0125,h*.82),(.0125,h*.95)]; lathe('Chai_nuoc_mam',pr,'sauce',p,seg=32); lathe('Nap',[(.0145,0),(.0145,.022),(0,.023)],'redpl' if i==0 else 'bluepl',(p[0],p[1],z+h*.93),seg=20); lathe('Nhan',[(.0346,h*.18),(.0346,h*.5)],'paper',p,seg=32)
        text('Chu_nm',('NƯỚC\nMẮM' if i==0 else 'XÌ\nDẦU'),.018,'redpaper',(p[0],p[1]-.0356,z+h*.38),(math.pi/2,0,0),.0002)
    lathe('Ong_dua',[(0,.004),(.038,0),(.042,.004),(.042,.12),(.038,.12),(.038,.01),(0,.01)],'bambood',(.76,1.52,z)); 
    for i in range(14): a=rnd.uniform(0,6.28); tube('Dua',[(.76+.02*math.cos(a),1.52+.02*math.sin(a),z+.01),(.76+.045*math.cos(a),1.52+.045*math.sin(a),z+.245)],[.0028,.0038],'woodx',seg=6)
    # rice cooker, thermos, chopping board
    lathe('Noi_com',[(0,0),(.12,0),(.135,.015),(.14,.09),(.14,.18),(.142,.185),(.135,.21),(.09,.235),(0,.245)],'ceramic',(1.12,1.42,z)); ring('Vanh_nc',.1415,.004,'steel',(1.12,1.42,z+.183)); box('Nut_nc',(1.09,1.268,z+.04),(1.15,1.285,z+.10),'redpl'); lathe('Num_nc',[(0,0),(.02,0),(.028,.02),(0,.028)],'black',(1.12,1.42,z+.243))
    lathe('Phich_nuoc',[(0,0),(.072,0),(.076,.01),(.076,.03),(.072,.035),(.072,.26),(.066,.28),(.045,.315),(.045,.325),(.036,.33),(.036,.37),(0,.375)],'redpl',(1.42,1.50,z)); ring('Vanh_ph',.074,.004,'alu',(1.42,1.50,z+.03)); ring('Vanh_ph',.070,.004,'alu',(1.42,1.50,z+.265)); tube('Quai_ph',[(1.35,1.5,z+.27),(1.34,1.48,z+.36),(1.42,1.47,z+.42),(1.50,1.48,z+.36),(1.49,1.5,z+.27)],.005,'alu')
    lathe('Thot',[(0,0),(.17,0),(.175,.006),(.175,.045),(.17,.05),(0,.05)],'chop',(-1.18,1.36,z)); box('Dao',(-1.30,1.30,z+.052),(-1.13,1.385,z+.055),'steel',.001,(0,0,.3)); tube('Can_dao',[(-1.10,1.375,z+.060),(-1.0,1.41,z+.060)],.012,'wood')
    for i in range(6): chili((-1.23+.022*i,1.45+.01*(i%2),z+.056),(0,0,rnd.uniform(-1,1)))
    for i in range(3): garlic((-1.10+.05*i,1.27-.02*(i%2),z+.05))
    greens((-1.62,1.46,z+.02),16,.30,.22,yaw=-.35,name='Rau_muong'); basket((-1.62,1.40,z),.17,.08)
    bowl((1.68,1.36,z),.062);
    for i in range(4): bowl((1.68,1.36,z+.022*(i+1)),.062)
    # banana bunch
    for r_ in range(2):
        for i in range(7):
            a=-.75+i*.25; tube('Chuoi',[(0,0,.02),(.03,0,.055),(.085,0,.065),(.135,0,.04),(.155,0,.02)],[.005,.013,.0165,.013,.004],'banana',(2.05,1.36,z+.02+.03*r_),(0,0,a-1.6),seg=8)
def wall_props():
    y=YB-.012; hp=math.pi/2
    # shelf with bowls and jars
    box('Ke_go',(.45,YB-.24,1.52),(2.05,YB,1.545),'woodx',.003)
    for x in(.55,1.95): tube('Ke_do',[(x,YB-.01,1.36),(x,YB-.20,1.52)],.008,'iron')
    for i,x in enumerate((.58,.72,.86)): 
        for k in range(3-i%2): bowl((x,YB-.12,1.546+.021*k),.056)
    for i,(x,m) in enumerate(((1.04,'clay'),(1.19,'sauce'),(1.32,'greenpl'),(1.46,'clay'))): lathe('Lo_gia_vi',[(0,0),(.042,0),(.05,.01),(.05,.10),(.038,.12),(.038,.13),(0,.13)],m,(x,YB-.12,1.546),seg=32); lathe('Nap_lo',[(.043,0),(.043,.02),(0,.024)],'redpl' if i%2 else 'wood',(x,YB-.12,1.546+.125),seg=32)
    pot((1.72,YB-.12,1.546),.085,.09)
    # hanging rail under the shelf
    tube('Thanh_treo',[(.62,YB-.05,1.42),(1.9,YB-.05,1.42)],.006,'steel')
    for i,x in enumerate((.72,.86,1.0)): tube('Cai_vot',[(x,YB-.06,1.42),(x,YB-.055,1.20)],.004,'steel'); lathe('Muoi_treo',[(0,0),(.025,.004),(.038,.02),(.036,.021),(.023,.007),(0,.003)],'alu',(x,YB-.075,1.185),(hp,0,0),seg=24)
    lathe('Chao_treo',[(0,0),(.09,.0),(.12,.03),(.123,.031),(.09,.004),(0,.004)],'soot',(1.22,YB-.045,1.24),(hp,0,0)); basket((1.58,YB-.03,1.24),.13,.07,'bamboo',(hp,0,0))
    # winnowing trays, conical hat left of the window
    for x,z,R in((-2.05,1.72,.27),(-1.86,1.18,.17)): lathe('Met_tre',[(0,.0),(R*.95,.0),(R,.03),(R*.985,.03),(R*.93,.006),(0,.006)],'bamboo',(x,y-.01,z),(hp,0,0)); ring('Vanh_met',R,.009,'bambood',(x,y-.035,z),(hp,0,0))
    lathe('Non_la',[(0,.20),(.05,.155),(.10,.105),(.15,.055),(.20,0),(.196,0),(.10,.10),(0,.19)],'palm',(-2.62,y-.02,1.55),(hp,0,0)); 
    for k in range(1,8): ring('Vanh_non',.2*k/8,.0011,'palm',(-2.62,y-.02-(.2-.2*k/8)*1.0,1.55),(hp,0,0))
    tube('Quai_non',[(-2.81,y-.02,1.55),(-2.75,y-.03,1.34),(-2.62,y-.03,1.27),(-2.49,y-.03,1.34),(-2.43,y-.02,1.55)],.004,'pinkpl')
    # garlic & chili strings
    for j in range(9): garlic((.30+rnd.uniform(-.015,.015),YB-.05,2.0-.055*j),1.15)
    tube('Day',[(.30,YB-.04,2.15),(.30,YB-.04,1.5)],.002,'palm',seg=5)
    for j in range(26): chili((.40+rnd.uniform(-.008,.008),YB-.04,2.05-.016*j),(rnd.uniform(-.5,.5),1.1,rnd.uniform(-2.2,-.9)))
    # block calendar
    box('Lich_bia',(2.22,YB-.022,1.50),(2.50,YB-.012,1.98),'redpaper',.002); box('Lich_bloc',(2.27,YB-.05,1.54),(2.45,YB-.022,1.76),'paper',.001); text('Ngay','23',.12,'redpaper',(2.36,YB-.051,1.61),(hp,0,0)); text('Thang','THÁNG CHẠP',.020,'redpaper',(2.36,YB-.051,1.72),(hp,0,0)); text('Nam','PHÚC LỘC THỌ',.030,'banana',(2.36,YB-.023,1.86),(hp,0,0))
    # Ong Tao shrine
    box('Ban_tho',(2.55,YB-.26,1.98),(2.97,YB,2.0),'wood',.003); box('Ban_tho_l',(2.55,YB-.02,2.0),(2.97,YB,2.36),'redpaper',.002); text('Chu_tho','TÁO QUÂN',.045,'banana',(2.76,YB-.022,2.22),(hp,0,0)); lathe('Bat_huong',[(0,0),(.04,0),(.055,.03),(.06,.07),(.055,.07),(.05,.05),(0,.05)],'ceramic',(2.76,YB-.12,2.0)); 
    for i in range(3): tube('Huong',[(2.75+.01*i,YB-.12,2.05),(2.74+.02*i,YB-.12,2.19)],.0012,'redpaper',seg=5)
    for s in(-1,1): lathe('Den_tho',[(0,0),(.012,.004),(.014,.02),(.006,.04),(0,.05)],'redbulb',(2.76+s*.13,YB-.12,2.03),seg=16)
def floor_props():
    s=stool((.36,.78,0),.25); copy(s,(-.52,.80,0),(0,0,-.35)); copy(s,(-2.15,-1.05,0),(0,0,.5)); t=copy(s,(1.9,-1.15,0),(0,0,.2)); copy(s,(1.905,-1.145,.045),(0,0,.24)); copy(s,(1.9,-1.15,.09),(0,0,.16))
    # clay water jar with ladle lid by the door
    lathe('Chum_nuoc',[(0,0),(.17,0),(.25,.14),(.29,.34),(.26,.52),(.19,.62),(.185,.64),(.215,.67),(.20,.68),(.17,.66),(.17,.62),(0,.60)],'clay',(-2.55,1.28,0),seg=80); lathe('Nap_chum',[(.225,0),(.225,.018),(0,.02)],'woodx',(-2.55,1.28,.682)); lathe('Gao_dua',[(0,0),(.05,.01),(.07,.05),(.066,.05),(.045,.014),(0,.005)],'wood',(-2.52,1.22,.70))
    basket((1.02,.80,0),.22,.13); greens((.93,.78,.07),26,.33,.30,yaw=.15); greens((1.02,.86,.07),14,.28,.3,'leaf',yaw=.5,name='Rau_cai')
    for i in range(5): tube('Sa',[(-.0,0,0),(.12,0,.01),(.30,.01,.05)],[.009,.007,.002],'stem',(.98+.012*i,.68+.02*i,.12),(0,0,.4+.1*i),seg=8)
    # wood cupboard (chan bat) on the camera side wall
    x0,x1,y0,y1=-1.55,-.55,-1.94,-1.52
    for x in(x0,x1-.05):
        for yy in(y0,y1-.05): box('Chan_chan',(x,yy,0),(x+.05,yy+.05,1.55),'wood',.004)
    for z in(.22,.62,1.02,1.52): box('Chan_dot',(x0,y0,z),(x1,y1,z+.03),'woodx',.003)
    for i in range(18): x=x0+.05+(x1-x0-.1)*(i+.5)/18; tube('Chan_nan',[(x,y1-.02,.65),(x,y1-.02,1.52)],.005,'wood',seg=6)
    for i in range(4): bowl((x0+.18+.2*i,-1.72,1.05),.06); bowl((x0+.18+.2*i,-1.72,1.075),.06)
    pot((x0+.25,-1.72,.25),.14,.15); basket((x0+.70,-1.72,.25),.17,.12); basket((x0+.3,-1.72,1.55),.2,.12,'bambood'); lathe('Phich2',[(0,0),(.07,0),(.07,.28),(.045,.33),(.036,.37),(0,.375)],'greenpl',(x0+.75,-1.72,1.55))
    # low round tray table + tray
    lathe('Mam',[(0,0),(.30,0),(.31,.012),(.325,.03),(.32,.031),(.30,.008),(0,.008)],'alu',(.75,-1.45,.27)); s2=copy(s,(.75,-1.45,0),(0,0,.4)); [bowl((.75+.18*math.cos(a),-1.45+.18*math.sin(a),.28),.058) for a in(.4,1.9,3.5,5.0)]
    # hanging bulb
    tube('Day_den',[(.95,.35,2.85),(.95,.35,2.28)],.003,'black',seg=6); lathe('Dui_den',[(.018,0),(.018,.05),(0,.055)],'black',(.95,.35,2.235),seg=20); lathe('Bong_den',[(0,0),(.016,.004),(.03,.025),(.028,.045),(.014,.07),(.014,.08)],'bulb',(.95,.35,2.16),seg=24)
    # broom by the door
    tube('Can_choi',[(-3.05,-.95,.02+.35),(-3.12,-.98,1.2)],.012,'bambood'); lathe('Choi',[(0,0),(.14,.0),(.10,.18),(.03,.36),(0,.37)],'straw',(-3.04,-.95,0),sc=(.4,1,1),seg=40)
def yard():
    obj('San_vuon',[(-9,-5,-.03),(-3.2,-5,-.03),(-3.2,5,-.03),(-9,5,-.03)],[(0,1,2,3)],'yard',smooth=False); box('Tuong_vuon',(-6.6,-5,0),(-6.45,5,1.9),'yardwall',0)
    def banana_plant(x,y,H,n,sd):
        r=random.Random(sd); tube('Than_chuoi',[(x,y,0),(x+.03,y,H*.5),(x,y+.02,H)],[.09,.075,.05],'trunk')
        for i in range(n):
            a=i*2.4+r.uniform(-.3,.3); L=r.uniform(1.0,1.5); el=r.uniform(.5,1.1); m=16; vs=[];fs=[]
            for k in range(m):
                t=k/(m-1); w=.20*math.sin(math.pi*min(1,.08+t*.92))**.6; d=L*t; rr=d*math.cos(el*(1-t*.9)); zz=d*math.sin(el)*(1-.75*t*t); jag=.02*r.uniform(-1,1); vs+=[(rr,-w+jag,zz-w*.25),(rr,0,zz),(rr,w+jag,zz-w*.25)]
            for k in range(m-1): q=k*3; fs+=[(q,q+3,q+4,q+1),(q+1,q+4,q+5,q+2)]
            obj('La_chuoi',vs,fs,'leaf2',(x,y,H),(0,0,a),sharp=3)
    banana_plant(-5.6,-.55,1.0,9,1); banana_plant(-5.9,.75,1.3,9,2); banana_plant(-5.2,1.7,.7,8,5)
    for i,(x,y) in enumerate(((-4.3,.75),(-4.5,-.95),(-5.0,.2))):
        lathe('Chau_cay',[(0,0),(.11,0),(.15,.2),(.165,.21),(.165,.24),(.14,.24),(.13,.2),(0,.2)],'terra',(x,y,-.03)); vs=[];fs=[]
        for k in range(130): a,b=leafmesh(rnd.uniform(.06,.12),.022,rnd.uniform(.1,.8)); R=Euler((rnd.uniform(-.8,.8),rnd.uniform(-1.3,.3),rnd.uniform(0,6.28))).to_matrix(); p=V((rnd.gauss(0,.09),rnd.gauss(0,.09),.25+rnd.random()*.38)); o=len(vs); vs+=[p+R@V(v) for v in a]; fs+=[tuple(q+o for q in f) for f in b]
        obj('Cay_canh',vs,fs,'leaf',(x,y,0),sharp=3)
    banana_plant(-1.9,4.1,.55,8,8); banana_plant(.75,4.3,.8,8,11); box('Hang_rao',(-5,5.6,0),(4,5.7,1.5),'yardwall',0)
def fx():
    # light shafts: noise-free emissive homogeneous volumes, one per gap between bars
    m,nt,o=new('beam'); e=nd(nt,'ShaderNodeEmission',{'Color':(1,.80,.52,1),'Strength':.022}); nt.links.new(e.outputs[0],o.inputs['Volume']); n=12
    m2=m.copy(); m2.name='K_beam2'; MAT['beam2']=m2; next(x for x in m2.node_tree.nodes if x.type=='EMISSION').inputs['Strength'].default_value=.030
    y0=YB; zlow=CH+(y0-(YB-.63))*(-SUN.z/-SUN.y)
    for i in range(-1,n):
        a=WX0+(WX1-WX0)*i/n+(.05 if i==0 else .008); b=WX0+(WX1-WX0)*(i+1)/n-(.05 if i==n-1 else .008)
        if i==n//2: a+=.018
        if i==n//2-1: b-=.018
        if i<0: a,b=WX0+.03,WX1-.03
        for z0,z1 in(((zlow,WZ1-.05),) if i<0 else ((max(zlow,WZ0+.23),WZ1-.23),(WZ1-.21,WZ1-.055))):
            top=[V((a,y0,z0)),V((b,y0,z0)),V((b,y0,z1)),V((a,y0,z1))]; bot=[p+SUN*((p.z-.002)/-SUN.z) for p in top]
            ob=obj('Tia_nang',top+bot,[(0,1,2,3),(7,6,5,4),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)],'beam2' if i<0 else 'beam',smooth=False); bm=bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(ob.data); bm.free(); ob.visible_shadow=False; ob.visible_diffuse=False; ob.visible_glossy=False
    # dust motes
    for g in range(4):
        vs=[];fs=[]
        for k in range(55):
            p=V((rnd.uniform(WX0,WX1),YB,rnd.uniform(zlow,WZ1))); p=p+SUN*rnd.uniform(.75,1)*0+SUN*rnd.uniform(.5,(p.z-.05)/-SUN.z); r=rnd.uniform(.0003,.0008); q=len(vs); vs+=[p+V(d)*r for d in((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))]; fs+=[tuple(q+j for j in f) for f in((0,2,4),(2,1,4),(1,3,4),(3,0,4),(2,0,5),(1,2,5),(3,1,5),(0,3,5))]
        ob=obj('Bui_nang',vs,fs,'dust',smooth=False); ob.visible_shadow=False; ob.visible_diffuse=False
        for f in(0,121,242): ob.location=(rnd.uniform(-.06,.06),rnd.uniform(-.05,.05),-.05*f/242+rnd.uniform(-.03,.03)); ob.keyframe_insert('location',frame=f)
    # steam above the pot
    steam_mat()
    for k,(w,h,dy,rz) in enumerate(((.17,.75,0,.0),(.14,.62,.05,.5))):
        ob=obj('Hoi_nuoc',[(-w*.7,0,0),(w*.7,0,0),(w*1.5,0,h),(-w*1.3,0,h)],[(0,1,2,3)],'steam',(-.605,1.40+dy,CH+.25),(0,0,rz),smooth=False,uv=[(0,0),(1,0),(1,1),(0,1)]); ob.visible_shadow=False; ob.visible_diffuse=False; ob.visible_glossy=False
def lights():
    s=light('Nang','SUN',(0,4,4),7.5,(1,.80,.56),angle=.011); s.rotation_euler=SUN.to_track_quat('-Z','Y').to_euler()
    w=light('Portal_cua_so','AREA',((WX0+WX1)/2,YB+.30,1.75),38,(.72,.86,1),(1.7,1.1),(-.65,0,.6)); d=light('Portal_cua','AREA',(-3.55,-.08,1.15),42,(1,.93,.80),(1.05,2.0),(0,0,.7))
    f=light('Fill_am','AREA',(.4,-1.6,2.5),30,(1,.80,.60),(2.4,1.0),(-.3,.4,.3)); b=light('Den_tron','POINT',(.95,.35,2.12),9,(1,.55,.25),shadow_soft_size=.03); r=light('Den_tho','POINT',(2.76,YB-.2,2.1),.8,(1,.10,.04),shadow_soft_size=.03); g=light('Lua_bep','POINT',(-.605,1.40,CH+.115),.35,(.2,.45,1),shadow_soft_size=.04)
    k=light('Key_mat','AREA',(2.3,-1.35,1.15),7,(1,.84,.66),(.8,.8),(.9,0,.28)); uc=light('Hat_gam_bep','AREA',(-.2,.55,.60),3.2,(1,.82,.62),(3.2,.2),(-.2,1.6,.15)); uc.visible_camera=False; uc.visible_glossy=False; k.visible_camera=False
    for o in(w,d,f): o.visible_camera=False; o.visible_glossy=(o is w)
    wd=bpy.data.worlds.get('W_Bep') or bpy.data.worlds.new('W_Bep'); bpy.context.scene.world=wd; bg=next(n for n in wd.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(.50,.68,.90,1); bg.inputs[1].default_value=1.6
def build():
    bo_do.bat_dau('BEP',3); all_mats()
    for f in(room,counter,counter_props,wall_props,floor_props,yard,fx,lights): f()
    print('kitchen objects',len(bo_do.COL.objects))
