// Shader của renderer "film" (GLSL ES 3). Toạ độ: mét, Z hướng lên (như Blender). Mỗi khung là trung bình của nhiều lượt vẽ;
// mỗi lượt lấy MỘT điểm trên từng đèn, một vị trí trên ống kính, một thời điểm trong lúc mở màn trập.
// Quy ước ảnh trung gian: rgb = ánh sáng tuyến tính, a = khoảng cách tới mắt; a ÂM = màu phẳng không qua phép màu phim
// (chữ, biển, màn hình: vật liệu MeshBasic toneMapped={false}).

/** Số đèn diện tích tối đa (bối cảnh + FilmArea của shot) và số đèn điểm. 16 texture mỗi shader là giới hạn của WebGL2. */
export const NL = 6;
export const NPT = 6;

export const COMMON = /* glsl */ `
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler2DShadow; precision highp sampler3D; precision highp sampler2DArray;
#define PI 3.14159265359
uniform uint uPass; uniform uint uSeed;
uint pcg(uint v){uint s=v*747796405u+2891336453u;uint w=((s>>((s>>28u)+4u))^s)*277803737u;return(w>>22u)^w;}
vec4 rnd4(vec2 px,uint k){uint h=pcg(uint(px.x)+pcg(uint(px.y)+pcg(k+uSeed*131u)));vec4 b;b.x=float(h);h=pcg(h);b.y=float(h);h=pcg(h);b.z=float(h);h=pcg(h);b.w=float(h);
  return fract(b/4294967296.+float(uPass)*vec4(.8191725134,.6710436067,.5497004779,.4502995221));}
float hash3(ivec3 p){return float(pcg(uint(p.x+8192)+pcg(uint(p.y+8192)+pcg(uint(p.z+8192)))))/4294967296.;}
float vnoise(vec3 p){ivec3 i=ivec3(floor(p));vec3 f=fract(p);f=f*f*f*(f*(f*6.-15.)+10.);
  #define H(a,b,c) hash3(i+ivec3(a,b,c))
  return mix(mix(mix(H(0,0,0),H(1,0,0),f.x),mix(H(0,1,0),H(1,1,0),f.x),f.y),mix(mix(H(0,0,1),H(1,0,1),f.x),mix(H(0,1,1),H(1,1,1),f.x),f.y),f.z);}
float fbm(vec3 p,int o){float a=1.,s=0.,n=0.;for(int i=0;i<o;i++){s+=a*vnoise(p);n+=a;a*=.5;p=p*2.03+17.1;}return s/n;}
`;

/** Cờ của một mảnh vật động (đặt trong snapshot.ts, đọc ở đây). */
export const FLAG = { noShadow: 1, untoned: 2, front: 4, back: 8, alpha: 16, big: 32, flat: 64, mirrored: 128, basic: 256, fur: 512, atlas: 1024 };
const FLAGS = Object.entries(FLAG)
  .map(([k, v]) => `#define F_${k.toUpperCase()} ${v}`)
  .join("\n");
/** Bảng thông số mảnh: 8 điểm ảnh mỗi mảnh, 256 mảnh mỗi hàng. Xương của nhân vật có xương cũng là các mảnh (chỉ dùng 3 điểm ảnh ma trận). */
export const PART_W = 8;
export const PART_ROW = 256;
const PART = /* glsl */ `
${FLAGS}
uniform sampler2D tPart;
vec4 part(int k,int c){return texelFetch(tPart,ivec2((k%${PART_ROW})*${PART_W}+c,k/${PART_ROW}),0);}
`;

/** uRef = ma trận soi gương (đơn vị khi vẽ thường): cả thế giới lật qua mặt sàn hoặc mặt gương, máy quay giữ nguyên.
 *  MOVE = đồ cử động của bối cảnh (ghế xoay…): cùng lưới + vân nướng sẵn, thêm ma trận dời/xoay của khung này. */
export const VS_STATIC = /* glsl */ `precision highp float;uniform mat4 uVP,uRef;in vec2 uv2;in vec4 mat;out vec3 vP,vN;out vec2 vUv;out vec4 vMat;
#ifdef MOVE
uniform mat4 uMove;
#endif
void main(){vP=position;vN=normal;vUv=uv2;vMat=mat;
#ifdef MOVE
  vP=(uMove*vec4(position,1.)).xyz;vN=mat3(uMove)*normal;
#endif
  gl_Position=uVP*(uRef*vec4(vP,1.));}`;

/** Vật động gộp chung một lưới; ma trận từng mảnh đọc từ tPart. uCast: 0 = vẽ hình, 1 = bản đồ bóng, 2 = bóng che ánh sáng dội. */
export const VS_DYN = /* glsl */ `precision highp float;precision highp int;precision highp sampler2D;${PART}
uniform mat4 uVP,uRef;uniform int uCast;in vec2 uv2;in vec3 tint;in float pid;in vec4 skI,skW;out vec3 vP,vN,vO;out vec2 vUv;out vec3 vTint;flat out int vK;
void main(){int k=int(pid+.5);vec4 a=part(k,0),b=part(k,1),c=part(k,2);
  if(skW.x>0.){a*=0.;b*=0.;c*=0.;for(int i=0;i<4;i++){float w=skW[i];if(w<=0.)break;int j=int(skI[i]+.5);a+=w*part(j,0);b+=w*part(j,1);c+=w*part(j,2);}}
  vec4 q=vec4(position,1.);vP=vec3(dot(a,q),dot(b,q),dot(c,q));
  vec3 u=vec3(a.x,b.x,c.x),v=vec3(a.y,b.y,c.y),w=vec3(a.z,b.z,c.z);vec3 n=mat3(cross(v,w),cross(w,u),cross(u,v))*normal;vN=n*inversesqrt(max(dot(n,n),1e-20));
  vO=position*vec3(length(u),length(v),length(w));vUv=uv2;vTint=tint;vK=k;int f=int(part(k,4).w+.5);
  if((uCast==1&&(f&F_NOSHADOW)!=0)||(uCast==2&&(f&(F_NOSHADOW|F_BIG))!=0)){gl_Position=vec4(0.,0.,-2.,1.);return;}
  gl_Position=uVP*(uRef*vec4(vP,1.));}`;
export const FS_SHADOW = `
#ifdef MOVE
in vec4 vMat;
#endif
out vec4 o;void main(){
#ifdef MOVE
  if(vMat.z<0.)discard; // kính trong: không đổ bóng
#endif
  o=vec4(1.);}`;

export const FS_MAIN = /* glsl */ `
in vec3 vP,vN;in vec2 vUv;
#ifdef DYN
${PART}
in vec3 vO,vTint; flat in int vK; uniform sampler2DArray tMaps,tNV; uniform vec3 uSky,uGnd; uniform vec3 uFillD[2],uFillC[2];
#else
in vec4 vMat; uniform sampler2D tCol,tNR;
#ifndef MOVE
uniform sampler2D tLM;
#endif
#endif
#if defined(DYN)||defined(MOVE)
uniform sampler3D tSH; uniform vec3 uSHmin,uSHmax,uSHn;
/** Ánh sáng dội tại P theo hướng N, nội suy từ lưới điểm đo trong phòng. */
vec3 bounce(vec3 P,vec3 N){vec3 g=clamp((P-uSHmin)/(uSHmax-uSHmin),0.,1.)*(uSHn-1.)+.5;vec3 c[9];for(int k=0;k<9;k++)c[k]=texture(tSH,vec3(g.xy/uSHn.xy,(float(k)*uSHn.z+g.z)/(9.*uSHn.z))).rgb;
  return max(vec3(0.),c[0]*.282095+.488603*(c[1]*N.y+c[2]*N.z+c[3]*N.x)+1.092548*(c[4]*N.x*N.y+c[5]*N.y*N.z+c[7]*N.x*N.z)+.315392*c[6]*(3.*N.z*N.z-1.)+.546274*c[8]*(N.x*N.x-N.y*N.y));}
#endif
layout(location=0) out vec4 o;
uniform vec3 uEye; uniform float uMirror; uniform vec4 uClip; uniform float uDebug; uniform bool uHasSet;
struct Light{vec3 p,n;float e;vec3 c;float w;float spec;mat4 vp;float tex;};
uniform Light uL[NL]; uniform sampler2DShadow tS[NL];
uniform vec3 uSunD,uSunC; uniform mat4 uSunVP[2]; uniform sampler2DShadow tSun[2]; uniform float uSunTex[2];
uniform vec3 uAmbD; uniform mat4 uAmbVP; uniform sampler2DShadow tAmb;
uniform vec4 uPt[NPT]; uniform vec3 uPtC[NPT]; // uPt.w: 1 = chỉ chiếu lên người (đồ tĩnh đã nướng sẵn đèn này)
uniform sampler2D tPano; uniform vec3 uPanoP,uPanoK; uniform float uK; uniform vec3 uBmin,uBmax;
#ifdef FLOOR
uniform sampler2D tMir; uniform mat4 uCamVP; uniform vec2 uRes;
#endif
float D(float nh,float a){float a2=a*a,d=nh*nh*(a2-1.)+1.;return a2/(PI*d*d);}
float Gv(float nl,float nv,float a){float a2=a*a;return .5/(nl*sqrt(nv*nv*(1.-a2)+a2)+nv*sqrt(nl*nl*(1.-a2)+a2)+1e-6);}
float F1(float c){float x=1.-clamp(c,0.,1.);float x2=x*x;return x2*x2*x;}
float shad(sampler2DShadow s,mat4 vp,vec3 P,out float inside){vec4 q=vp*vec4(P,1.);vec3 c=q.xyz/q.w*.5+.5;inside=(q.w>0.&&all(greaterThan(c,vec3(0.)))&&all(lessThan(c,vec3(1.))))?1.:0.;return inside>0.?texture(s,c):1.;}
vec3 pano(vec3 P,vec3 r,float lod){vec3 d=r;if(uHasSet){vec3 t=(mix(uBmin,uBmax,step(0.,r))-P)/(r+sign(r)*1e-6+1e-9);float k=min(t.x,min(t.y,t.z));d=normalize(P+r*max(k,0.)-uPanoP);}
  return textureLod(tPano,vec2(atan(d.x,d.y)/(2.*PI)+.5,asin(clamp(d.z,-1.,1.))/PI+.5),lod).rgb*uPanoK;}
vec3 vndf(vec3 V,vec3 N,float a,vec2 u){vec3 T=normalize(abs(N.z)<.99?cross(vec3(0,0,1),N):vec3(1,0,0)),B=cross(N,T);vec3 v=vec3(dot(V,T),dot(V,B),max(dot(V,N),1e-3));vec3 vh=normalize(vec3(a*v.x,a*v.y,v.z));float ph=2.*PI*u.x,z=(1.-u.y)*(1.+vh.z)-vh.z,s=sqrt(clamp(1.-z*z,0.,1.));vec3 h=vec3(s*cos(ph),s*sin(ph),z)+vh;h=normalize(vec3(a*h.x,a*h.y,max(0.,h.z)));return normalize(T*h.x+B*h.y+N*h.z);}
float G1(float c,float a){float a2=a*a;return 2.*c/(c+sqrt(a2+(1.-a2)*c*c)+1e-6);}
vec3 bumpN(vec3 N,vec3 q0,vec3 q1,float h){vec3 R1=cross(q1,N),R2=cross(N,q0);float d=dot(q0,R1);vec3 g=sign(d)*(dFdx(h)*R1+dFdy(h)*R2);return normalize(abs(d)*N-g);}
void main(){
  vec3 P=vP,V=normalize(uEye-P);vec4 r0=rnd4(gl_FragCoord.xy,1u),r1=rnd4(gl_FragCoord.xy,2u);
  // lượt soi gương: uEye = mắt đã lật qua mặt gương, uClip = chỉ giữ phần trước mặt gương
  if(dot(uClip,vec4(P,1.))<.0005)discard;
  float dist=length(P-uEye);
  vec3 q0=dFdx(P),q1=dFdy(P),Ng=normalize(cross(q0,q1));if(dot(Ng,V)<0.)Ng=-Ng;vec3 N=normalize(vN);if(dot(N,Ng)<0.)N=-N;
  vec3 alb,ind,emi=vec3(0.);float rough,metal=0.,coat=0.,crough=.18,f0=.04,socc=1.;
#ifdef DYN
  vec4 p3=part(vK,3),p4=part(vK,4),p5=part(vK,5),p6=part(vK,6);int fl=int(p4.w+.5);
  {bool fr=gl_FrontFacing;if((fl&F_MIRRORED)!=0)fr=!fr;if(uMirror<0.)fr=!fr;if(((fl&F_FRONT)!=0&&!fr)||((fl&F_BACK)!=0&&fr))discard;}
  vec4 tx=p4.z>-.5?texture(tMaps,vec3(vUv,p4.z)):vec4(1.);alb=p3.rgb*vTint*tx.rgb;
  if((fl&F_ALPHA)!=0&&p3.a*tx.a<=r0.w)discard; // trong suốt = tỉ lệ số lượt vẽ, tự hoà đúng thứ tự trước/sau
  if((fl&F_UNTONED)!=0){o=vec4(alb,-dist);return;}
  if((fl&F_BASIC)!=0){o=vec4(alb,dist);return;}
  if((fl&F_FLAT)!=0)N=Ng;
  if((fl&F_FUR)!=0)N=Ng=normalize(vN); // sợi lông: sáng theo mặt da bên dưới, không theo mặt dải lông
  rough=clamp(p4.x,.08,1.);metal=p4.y;emi=p5.rgb*(p6.w>.5?tx.rgb:vec3(1.));coat=p6.x;crough=max(p6.y,.05);int sf=int(p5.w+.5);
  vec3 Ns=N;
  if((fl&F_ATLAS)!=0){ // nhân vật dựng riêng: màu + pháp tuyến + mặt nạ kim loại nướng sẵn (lib/nhanvat.tsx)
    vec4 p7=part(vK,7);vec3 e=texture(tNV,vec3(vUv,p7.x),-.6).rgb;alb=vTint*p3.rgb*mix(e/12.92,pow((e+.055)/1.055,vec3(2.4)),step(.04045,e));
    float h=0.;if(p7.z>0.)h=(vnoise(vO*1150.)-.5)*p7.z;
    if(p7.y>-.5){vec3 nr=texture(tNV,vec3(vUv,p7.y),-.6).rgb;metal=nr.b*.88;rough=mix(rough,.3,nr.b);h*=1.-nr.b;
      vec2 s0=dFdx(vUv),s1=dFdy(vUv);vec3 a1=cross(q1,N),a0=cross(N,q0);vec3 T=a1*s0.x+a0*s1.x,B=a1*s0.y+a0*s1.y;float dm=max(dot(T,T),dot(B,B));float sc=dm<=0.?0.:inversesqrt(dm)*sign(dot(cross(q0,q1),N));vec2 n2=nr.xy*2.-1.;N=normalize(T*(n2.x*sc)+B*(n2.y*sc)+N*sqrt(max(.05,1.-dot(n2,n2))));}
    if(h!=0.)N=bumpN(N,q0,q1,h);if(!(dot(N,N)>.5&&dot(N,Ns)>.2))N=Ns; // tam giác quá nhỏ: đạo hàm hỏng thì bỏ qua
  }else if((fl&F_FUR)==0){ // vân bề mặt theo loại (surface() trong lib/kit.tsx); 0 = nhựa đồ chơi, lăn tăn rất mịn
    float h=0.;
    if(sf==0)h=fbm(vO*130.,4)*.0005*(1.-metal);
    else if(sf<=2){float n=fbm(vO*2.6,4);alb*=.90+.20*n;h=fbm(vO*46.,5)*.0006;rough=.9;}
    else if(sf==3||sf==7){float g=vnoise(vO*vec3(3.,70.,70.))*.6+vnoise(vO*vec3(9.,240.,240.))*.4;alb*=.80+.40*g;rough=clamp(rough*(.8+.4*g),.2,1.);h=g*.0004;}
    else if(sf==4){rough=.16+.10*fbm(vO*9.,3);h=fbm(vO*7.,2)*.0012;}
    else if(sf<=6){float n=vnoise(vO*vec3(520.,520.,520.));alb*=(.86+.28*n)*(.93+.14*fbm(vO*5.,3));h=n*(sf==6?.0016:.0007);rough=.95;}
    else if(sf==8){rough=clamp(rough+.12*(fbm(vO*30.,3)-.5),.08,1.);}
    else if(sf==10){float n=fbm(vO*38.,3);alb*=vec3(.97+.06*n,.94+.12*n,.93+.14*n);h=vnoise(vO*900.)*.00012+n*.0004;rough=clamp(rough+.14*(n-.5),.3,1.);alb*=1.+vec3(.22,.10,.06)*pow(1.-max(dot(N,V),0.),2.5);} // da: lỗ chân lông mịn, rìa ửng ấm
    else if(sf==9||sf==11){ // vải may của người kiểu Phim: 9 = dệt trơn, 11 = dệt chéo (kaki, bò)
      vec3 no=abs(cross(dFdx(vO),dFdy(vO)));vec2 u=no.x>no.y&&no.x>no.z?vO.zy:no.y>no.z?vO.xz:vO.xy;float px=max(length(q0),length(q1));
      vec2 q=u*(sf==9?430.:520.);float sd=hash3(ivec3(floor(q.x),0,3)),sn=hash3(ivec3(0,floor(q.y),5));float ck=mod(floor(q.x)+floor(q.y),2.);
      float so=sf==9?mix(abs(sin(PI*q.x)),abs(sin(PI*q.y)),ck):abs(sin(PI*(q.x+q.y)*.5));float mo=1.-smoothstep(.35,1.1,px*(sf==9?430.:520.));
      float bs=fbm(vO*vec3(14.,14.,14.),4),xo=vnoise(vO*260.);
      alb*=mix(1.,(sf==9?.72+.42*so:.66+.5*so)*(.9+.2*mix(sd,sn,ck)),mo)*(.88+.24*bs)*(.95+.10*xo);
      h=so*.00035*mo+bs*.0011+xo*.00018;rough=.92;alb+=alb*.35*pow(1.-max(dot(N,V),0.),3.); // lông tơ bắt sáng ở rìa
    }
    else if(sf==14){float g=vnoise(vO*vec3(150.,5.,150.))*.6+vnoise(vO*vec3(420.,9.,420.))*.4;alb*=.45+1.05*g;h=g*.0016;rough=.55;} // tấm tóc dài, bím: rãnh sợi chạy dọc
    else if(sf==12){float n=fbm(vO*vec3(120.),3);alb*=.9+.2*n;h=n*.0005;rough=clamp(rough+.25*(n-.5),.2,1.);}
    else rough=clamp(rough+.1*(fbm(vO*30.,3)-.5),.08,1.);
    if(h!=0.)N=bumpN(N,q0,q1,h);
  }
  if(uHasSet)ind=bounce(P,N);
  else ind=mix(uGnd,uSky,N.z*.5+.5)+uFillC[0]*max(dot(N,uFillD[0]),0.)+uFillC[1]*max(dot(N,uFillD[1]),0.);
#else
#ifdef MOVE
  if(vMat.z<0.&&r0.w>mix(1.+vMat.z,1.,F1(max(dot(N,V),0.))))discard; // kính trong (xuat.py ghi -độ trong): thưa lượt vẽ, nhìn xiên thì phản chiếu rõ hơn
#endif
  vec3 Ns=N;
  alb=texture(tCol,vUv).rgb;vec3 nr=texture(tNR,vUv).rgb;rough=nr.b;metal=vMat.x;coat=vMat.y;crough=.03;f0=pow((vMat.w-1.)/(vMat.w+1.),2.);
#ifndef MOVE
  ind=texture(tLM,vUv).rgb;
#endif
  {vec2 s0=dFdx(vUv),s1=dFdy(vUv);vec3 p1=cross(q1,N),p0=cross(N,q0);vec3 T=p1*s0.x+p0*s1.x,B=p1*s0.y+p0*s1.y;float dm=max(dot(T,T),dot(B,B));float sc=dm==0.?0.:inversesqrt(dm)*sign(dot(cross(q0,q1),N));vec2 n2=nr.xy*2.-1.;float nz=sqrt(max(0.,1.-dot(n2,n2)));N=normalize(T*(n2.x*sc)+B*(n2.y*sc)+N*nz);}
#ifdef MOVE
  ind=bounce(P,N);
#endif
  socc=mix(clamp(dot(ind,vec3(.3333))*1.6,0.,1.),.85,metal);
#endif
  float nv0=dot(N,V);if(nv0<.02)N=normalize(N+V*(.02-nv0));float nv=max(dot(N,V),.06);
  float a=max(rough*rough,.012),ac=max(crough*crough,.012);vec3 F0=mix(vec3(f0),alb,metal);float cF=coat*(.04+.96*F1(nv));
  // vật động che bớt ánh sáng dội: mỗi lượt thử một hướng trên mặt cầu
  float in_,av=shad(tAmb,uAmbVP,P+Ns*.006,in_);float m=1.-4.*max(dot(Ns,uAmbD),0.)*(1.-av);
  float kd=(1.-metal)*(1.-(f0+(1.-f0)*F1(nv))*.6)*(1.-cF);
  vec3 dif=ind*m,spc=vec3(0.);
  for(int i=0;i<NPT;i++){if(uPtC[i].r+uPtC[i].g+uPtC[i].b<=0.)continue;
#ifndef DYN
    if(uPt[i].w>.5)continue;
#endif
    vec3 l=uPt[i].xyz-P;float d2=max(dot(l,l),1e-4);l*=inversesqrt(d2);dif+=uPtC[i]*max(dot(N,l),0.)/d2;}
  for(int i=0;i<=NL;i++){vec3 l,E;float s=1.,ax=0.,sp=1.;
    if(i<NL){
      #define GET(j) if(i==j){if(uL[j].e<=0.)continue;vec3 d=uL[j].p-P;float d2=dot(d,d);float di=sqrt(d2);l=d/di;float cl=max(dot(-l,uL[j].n),0.);float g=dot(Ns,l);if(cl<=0.||g<=-.1)continue;float q;s=shad(tS[j],uL[j].vp,P+Ns*(di*uL[j].tex*(1.5+2.*(1.-max(g,0.)))+.0012),q)*q;E=uL[j].c*(uL[j].e/PI*cl/d2);ax=uL[j].w/(di*sqrt(uK));sp=uL[j].spec;}
      LIGHTS
    }else{if(uSunC.r+uSunC.g+uSunC.b<=0.)continue;l=uSunD;float g=dot(Ns,l);if(g<=-.1)continue;float q;s=shad(tSun[0],uSunVP[0],P+Ns*(uSunTex[0]*2.5+.0008),q);if(q<.5)s=shad(tSun[1],uSunVP[1],P+Ns*uSunTex[1]*2.5,q);E=uSunC;ax=.01;}
    if(s<=0.)continue;float nl=dot(N,l);if(nl<=0.)continue;E*=s*nl;dif+=E/PI;
    vec3 h=normalize(l+V);float nh=max(dot(N,h),0.),vh=max(dot(V,h),0.);float a1=min(1.,a+ax);vec3 F=F0+(1.-F0)*F1(vh);spc+=sp*E*F*D(nh,a1)*Gv(nl,nv,a1)*(1.-cF);
    if(coat>0.){float a2=min(1.,ac+ax);spc+=sp*E*coat*(.04+.96*F1(vh))*D(nh,a2)*Gv(nl,nv,a2);}
  }
  // phản chiếu xung quanh: một tia GGX mỗi điểm ảnh mỗi lượt
  {vec3 h=vndf(V,N,a,r0.xy),r=reflect(-V,h);float nl=dot(N,r);if(nl>0.&&dot(Ng,r)>0.){vec3 F=F0+(1.-F0)*F1(dot(V,h));vec3 L;
#ifdef FLOOR
    // sàn: dò trong ảnh soi gương (dựng lại điểm ảo từ khoảng cách lưu ở kênh a), không thấy thì dùng ảnh toàn cảnh
    L=pano(P,r,1.+rough*3.);if(uMirror>0.){vec3 rm=vec3(r.xy,-r.z);vec2 u=gl_FragCoord.xy/uRes;float t=0.;bool ok=false;for(int k=0;k<5;k++){float ca=abs(texture(tMir,u).a);
        vec3 Q=P+rm*max(t,.001);vec3 dir=k==0?normalize(P-uEye):normalize(Q-uEye);vec3 X=uEye+dir*ca;t=max(dot(X-P,rm),.002);vec4 q=uCamVP*vec4(P+rm*t,1.);u=q.xy/q.w*.5+.5;ok=q.w>0.&&all(greaterThan(u,vec2(.002)))&&all(lessThan(u,vec2(.998)));if(!ok)break;}
      if(ok)L=textureLod(tMir,u,0.).rgb;}
#else
    L=pano(P,r,1.+rough*4.)*socc*clamp(m*.5+.5,0.,1.);
#endif
    spc+=min(L,vec3(12.))*F*G1(nl,a)*(1.-cF);}
   if(coat>0.){vec3 h2=vndf(V,N,ac,r1.xy),r2=reflect(-V,h2);if(dot(N,r2)>0.)spc+=min(pano(P,r2,1.5),vec3(12.))*socc*coat*(.04+.96*F1(dot(V,h2)))*G1(dot(N,r2),ac);}}
#ifdef DYN
  if(sf==14&&(fl&F_FUR)!=0)spc*=mix(vec3(.16),alb*1.6,.35); // sợi tóc: ánh bóng mỏng, ngả theo màu tóc; ngược sáng cửa sổ không hoá bạc
#endif
  spc=min(spc,vec3(metal>.5?6.:3.));vec3 c=alb*kd*dif+spc+emi;
  if(uDebug>.5)c=uDebug<1.5?ind:uDebug<2.5?alb:uDebug<3.5?N*.5+.5:uDebug<4.5?spc:uDebug<5.5?dif-ind*m:vec3(m);
  o=vec4(c,dist);
}`;

export const FS_EMIS = /* glsl */ `in vec3 vP;in vec4 vMat;out vec4 o;uniform vec3 uEye;uniform vec4 uClip;void main(){if(dot(uClip,vec4(vP,1.))<.0005)discard;o=vec4(vMat.rgb,length(vP-uEye));}`;
/** Mặt gương phẳng: đọc ảnh cảnh đã lật (tWall) đúng điểm ảnh đang vẽ. Gương nhìn thấy TRONG một mặt phản chiếu khác, hoặc gương quá
 *  nhỏ/thừa (uLive 0), dùng ảnh toàn cảnh. vMat.yz = rộng, cao (m); vMat.w = 1 gương tròn. */
export const FS_GUONG = /* glsl */ `in vec3 vP,vN;in vec2 vUv;in vec4 vMat;out vec4 o;uniform sampler2D tWall,tPano;uniform vec3 uEye,uPanoP,uPanoK,uBmin,uBmax;uniform vec4 uClip;uniform float uMirror,uLive;
void main(){if(dot(uClip,vec4(vP,1.))<.0005)discard;vec3 V=normalize(uEye-vP),N=normalize(vN);float dist=length(vP-uEye);if(dot(N,V)<0.)N=-N;vec4 c;
  if(uMirror>0.&&uLive>.5){c=texelFetch(tWall,ivec2(gl_FragCoord.xy),0);}
  else{vec3 r=reflect(-V,N);vec3 t=(mix(uBmin,uBmax,step(0.,r))-vP)/(r+sign(r)*1e-6+1e-9);vec3 d=normalize(vP+r*max(min(t.x,min(t.y,t.z)),0.)-uPanoP);
    c=vec4(textureLod(tPano,vec2(atan(d.x,d.y)/(2.*PI)+.5,asin(clamp(d.z,-1.,1.))/PI+.5),0.).rgb*uPanoK,1.);}
  // mép vát sáng nhẹ, lớp bạc ngả xanh, chút bụi: gương dùng hằng ngày chứ không phải lỗ thủng trên tường
  vec2 q=abs(vUv-.5)*vMat.yz;float e=vMat.w>.5?(.5-length(vUv-.5))*min(vMat.y,vMat.z):min(vMat.y*.5-q.x,vMat.z*.5-q.y);
  vec2 m=vUv*vMat.yz;float h=.012+.03*smoothstep(.5,.8,fbm(vec3(m*7.,3.),4))+.03*exp(-e/.03);
  vec3 k=vec3(.905,.93,.915)*(1.-h)*mix(.72,1.,smoothstep(.0015,.004,e))*(1.+.10*smoothstep(.013,.012,e));
  o=c.a<0.?vec4(c.rgb*k,-dist):vec4(c.rgb*k+h*vec3(.35,.36,.35),dist);}`;
export const VS_DUST = /* glsl */ `precision highp float;uniform mat4 uVP;uniform vec3 uDust[4];in vec4 mat;void main(){gl_Position=uVP*vec4(position+uDust[int(mat.x)%4],1.);}`;
export const FS_DUST = `out vec4 o;void main(){o=vec4(5.5,4.4,2.86,2.);}`;
export const FS_STEAM = /* glsl */ `in vec3 vP;in vec2 vUv;out vec4 o;uniform float uT;void main(){vec2 u=vUv;vec3 p=vec3(u*vec2(1.3,1.9)-vec2(0.,uT*.405),uT*.24)*2.4;p+=.9*(vec3(vnoise(p+3.),vnoise(p+13.),vnoise(p+23.))-.5)*2.;float n=(fbm(p,5)-.5)*.80+.53;
  float x=abs(u.x*2.-1.);float a=(1.-smoothstep(.15,.95,x))*(1.-smoothstep(.25,1.,u.y))*clamp(u.y/.12,0.,1.)*clamp((n-.42)/.36,0.,1.)*.62;o=vec4(vec3(1.,.9,.76)*1.25*a,a);}`;
/** Tia nắng thể tích: vẽ cả mặt trước (−) lẫn mặt sau (+) của khối kín, cộng quãng đường tia nhìn đi trong khối. */
export const FS_BEAM = /* glsl */ `in vec3 vP;in vec4 vMat;layout(location=0) out vec4 o;layout(location=1) out vec4 o1;uniform vec3 uEye;uniform sampler2D tMain;uniform vec2 uRes;uniform float uInv;
void main(){float d=min(length(vP-uEye),abs(texture(tMain,gl_FragCoord.xy/uRes).a));o=vec4((gl_FrontFacing?-1.:1.)*d*vMat.x*vec3(1.,.8,.52)*uInv,0.);o1=vec4(0.);}`;

export const VS_QUAD = `void main(){gl_Position=vec4(position.xy,0.,1.);}`;
export const FS_ACC = /* glsl */ `uniform sampler2D tMain;uniform vec2 uRes;uniform float uInv;layout(location=0) out vec4 o;layout(location=1) out vec4 o1;
void main(){vec4 c=texture(tMain,gl_FragCoord.xy/uRes);bool raw=c.a<0.;o=raw?vec4(0.):vec4(min(c.rgb,vec3(60.)),1.)*uInv;o1=raw?vec4(c.rgb,1.)*uInv:vec4(0.);}`;
/** Phép màu phim (LUT AgX lấy từ Blender) cho phần được chiếu sáng, ghép phần màu phẳng (chữ, biển) theo tỉ lệ phủ. */
export const FS_TONE = /* glsl */ `uniform sampler2D tAcc,tRaw;uniform sampler3D tLut;uniform vec2 uRes;uniform float uN;out vec4 o;
vec3 enc(vec3 c){c=clamp(c,0.,1.);return mix(c*12.92,1.055*pow(max(c,vec3(1e-6)),vec3(1./2.4))-.055,step(.0031308,c));}
void main(){vec2 u=gl_FragCoord.xy/uRes;vec4 a=texture(tAcc,u),r=texture(tRaw,u);vec3 c=max(a.rgb/max(a.a,1e-4),vec3(1e-6));vec3 p=clamp((log2(c/.18)+12.5)/20.5,0.,1.);p=p*(uN-1.)/uN+.5/uN;
  float w=clamp(r.a,0.,1.);o=vec4(mix(texture(tLut,p).rgb,enc(r.rgb/max(r.a,1e-4)),w),1.);}`;
export const FS_BLUR = /* glsl */ `uniform sampler2D tIn,tCurve;uniform vec2 uStep;uniform float uSig;uniform bool uFirst;uniform vec2 uBRes;out vec4 o;
void main(){vec2 u=gl_FragCoord.xy/uBRes;vec3 s=vec3(0.);float w=0.;for(int i=-24;i<=24;i++){float x=float(i)*uSig/8.;float g=exp(-.5*x*x/(uSig*uSig));vec3 c=texture(tIn,u+uStep*x).rgb;
  if(uFirst)c=vec3(texture(tCurve,vec2(c.r,.25)).r,texture(tCurve,vec2(c.g,.25)).r,texture(tCurve,vec2(c.b,.25)).r);s+=g*c;w+=g;}o=vec4(s/w,1.);}`;
/** Chỉnh màu cuối: quầng sáng nhẹ (screen), đường cong tương phản, tối góc, hạt phim. */
export const FS_GRADE = /* glsl */ `uniform sampler2D tIn,tBloom,tCurve;uniform vec2 uRes;out vec4 o;
void main(){vec2 u=gl_FragCoord.xy/uRes;vec3 a=texture(tIn,u).rgb,b=texture(tBloom,u).rgb;vec3 c=mix(a,1.-(1.-a)*(1.-b),.32);c=vec3(texture(tCurve,vec2(c.r,.75)).r,texture(tCurve,vec2(c.g,.75)).r,texture(tCurve,vec2(c.b,.75)).r);
  float d=length((u-.5)*uRes)/length(.5*uRes);float v=cos(PI/11.*d);v*=v;c*=v*v;vec4 r=rnd4(gl_FragCoord.xy,9u);o=vec4(c+(r.x-r.y)*.010,1.);}`;
