# Fisterra Blender Detail v2 - Basis 3D-Karte (Kataster/OSM/PNOA CC BY 4.0)
# Google-Satellitenbilder werden NICHT kopiert (Lizenz). Innenraeume:
# Rekonstruktion nach oeffentlichen Beschreibungen, keine vermessenen Plaene.
import bpy, json, math, os, random
from mathutils import Vector
BASE=r"C:\Users\Lars\gta-fisterra-blender-browser"
d=json.load(open(os.path.join(BASE,"fisterra-data.json"),encoding="utf-8"))
x=json.load(open(os.path.join(BASE,"fisterra-extra.json"),encoding="utf-8"))
ASSETS=os.path.join(BASE,"assets"); OUT=os.path.join(BASE,"fisterra-komplett.blend")
random.seed(42)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene; scene.unit_settings.system='METRIC'
try: scene.render.engine='BLENDER_EEVEE_NEXT'
except: pass
world=bpy.data.worlds.new("World"); scene.world=world; world.use_nodes=True
world.node_tree.nodes["Background"].inputs[0].default_value=(0.55,0.75,0.95,1)
def srgb(h):
    h=h.lstrip('#'); v=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(c/12.92 if c<=0.04045 else ((c+0.055)/1.055)**2.4 for c in v)+(1,)
def mat_vcol(name,rough=0.9,emit=0):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree
    bsdf=nt.nodes["Principled BSDF"]; bsdf.inputs["Roughness"].default_value=rough
    vc=nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name="Col"
    nt.links.new(vc.outputs["Color"],bsdf.inputs["Base Color"])
    if emit:
        bsdf.inputs["Emission Strength"].default_value=emit
        nt.links.new(vc.outputs["Color"],bsdf.inputs["Emission Color"])
    return m
MAT=mat_vcol("VertexFarben"); MAT_EMIT=mat_vcol("VertexFarben_Leuchtend",0.5,0.6)
def collection(name,parent=None):
    c=bpy.data.collections.new(name); (parent or scene.collection).children.link(c); return c
COL={n:collection(n) for n in ["01_Gelaende_Strassen","02_Gebaeude","03_Vegetation","04_Fahrzeuge_Boote","05_Personen_Tiere","06_Details","07_Beschriftungen"]}
COL_IN=collection("08_Innenraeume_Rekonstruktion")
class B:
    def __init__(self): self.v=[];self.f=[];self.c=[]
    def quad(self,pts,col):
        i=len(self.v); self.v+=pts; self.f.append(tuple(range(i,i+len(pts)))); self.c+=[srgb(col)]*len(pts)
    def box(self,cx,cy,cz,sx,sy,sz,col,rot=0):
        ca,sa=math.cos(rot),math.sin(rot); pts=[]
        for dz in (-sz/2,sz/2):
            for dx,dy in ((-sx/2,-sy/2),(sx/2,-sy/2),(sx/2,sy/2),(-sx/2,sy/2)):
                pts.append((cx+dx*ca-dy*sa,cy+dx*sa+dy*ca,cz+dz))
        for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            self.quad([pts[i] for i in f],col)
    def cyl(self,cx,cy,cz,r,h,col,seg=8,rot=0,axis='z'):
        ring=[]
        for dz in (-h/2,h/2):
            r_=[]
            for k in range(seg):
                a=2*math.pi*k/seg+rot
                if axis=='z': r_.append((cx+math.cos(a)*r,cy+math.sin(a)*r,cz+dz))
                elif axis=='x': r_.append((cx+dz,cy+math.cos(a)*r,cz+math.sin(a)*r))
                else: r_.append((cx+math.cos(a)*r,cy+dz,cz+math.sin(a)*r))
            ring.append(r_)
        for k in range(seg):
            k2=(k+1)%seg; self.quad([ring[0][k],ring[0][k2],ring[1][k2],ring[1][k]],col)
        self.quad(ring[1],col); self.quad(list(reversed(ring[0])),col)
    def cone(self,cx,cy,cz,r,h,col,seg=8):
        base=[(cx+math.cos(2*math.pi*k/seg)*r,cy+math.sin(2*math.pi*k/seg)*r,cz) for k in range(seg)]
        for k in range(seg): self.quad([base[k],base[(k+1)%seg],(cx,cy,cz+h)],col)
    def sphere(self,cx,cy,cz,r,col,seg=8,rings=5,sz=1.0):
        rows=[]
        for j in range(rings+1):
            ph=math.pi*j/rings; row=[]
            for k in range(seg):
                th=2*math.pi*k/seg
                row.append((cx+r*math.sin(ph)*math.cos(th),cy+r*math.sin(ph)*math.sin(th),cz+r*sz*math.cos(ph)))
            rows.append(row)
        for j in range(rings):
            for k in range(seg):
                k2=(k+1)%seg; self.quad([rows[j][k],rows[j][k2],rows[j+1][k2],rows[j+1][k]],col)
    def prism(self,pts,z0,z1,col_wall,col_roof=None):
        n=len(pts)
        for k in range(n):
            a,b=pts[k],pts[(k+1)%n]
            self.quad([(a[0],a[1],z0),(b[0],b[1],z0),(b[0],b[1],z1),(a[0],a[1],z1)],col_wall)
        self.quad([(p[0],p[1],z1) for p in pts],col_roof or col_wall)
    def band(self,pts,hw,z,col):
        for (x0,y0),(x1,y1) in zip(pts,pts[1:]):
            dx,dy=x1-x0,y1-y0; L=math.hypot(dx,dy)
            if L<0.1: continue
            nx,ny=-dy/L*hw,dx/L*hw
            self.quad([(x0+nx,y0+ny,z),(x0-nx,y0-ny,z),(x1-nx,y1-ny,z),(x1+nx,y1+ny,z)],col)
    def build(self,name,col,material=MAT):
        me=bpy.data.meshes.new(name); me.from_pydata(self.v,[],self.f); me.update()
        layer=me.color_attributes.new(name="Col",type='FLOAT_COLOR',domain='CORNER')
        for loop in me.loops: layer.data[loop.index].color=self.c[loop.vertex_index]
        me.materials.append(material)
        ob=bpy.data.objects.new(name,me); col.objects.link(ob); return ob
# --- Gelaende ---
b=B(); b.quad([(-6000,-6000,-0.5),(6000,-6000,-0.5),(6000,6000,-0.5),(-6000,6000,-0.5)],"#1d5f7a"); b.build("Atlantik",COL["01_Gelaende_Strassen"])
b=B(); b.quad([(p[0],p[1],0) for p in d['REAL_LAND']],"#7d9b62")
for isl in d['REAL_ISLETS']:
    if len(isl)>=3: b.quad([(p[0],p[1],0.2) for p in isl],"#8a877d")
for key,col,z in [('REAL_BEACHES',"#e6d3a3",0.08),('REAL_GREEN',"#5d8a4a",0.07),('REAL_PAVED',"#b5aea0",0.09),('REAL_ROCK',"#8a877d",0.1)]:
    for p in d.get(key,[]):
        if len(p)>=3: b.quad([(q[0],q[1],z) for q in p],col)
b.build("Land_Strande_Gruen_Fels",COL["01_Gelaende_Strassen"])
b=B()
for x0,y0,x1,y1,c in d['ground']: b.quad([(x0,y0,0.05),(x1,y0,0.05),(x1,y1,0.05),(x0,y1,0.05)],c)
b.build("Bodenmosaik_PNOA_30860",COL["01_Gelaende_Strassen"])
b=B()
for a in d['areas']:
    pts=a['p'][:-1] if a['p'] and a['p'][0]==a['p'][-1] else a['p']
    if len(pts)>=3: b.quad([(p[0],p[1],0.12) for p in pts],a['pr'].get('c','#cccccc'))
b.build("Flaechen_OSM",COL["01_Gelaende_Strassen"])
b=B()
for r in d['droads']: b.band(r['p'],max(r['w'],1.5)/2,0.18,r['c'])
b.build("Strassen_Gehwege_OSM_93km",COL["01_Gelaende_Strassen"])
# Strassenmarkierungen: Mittellinien gestrichelt + Zebrastreifen (OSM)
b=B()
for r in d['droads']:
    if r['w']<4.5: continue
    for (x0,y0),(x1,y1) in zip(r['p'],r['p'][1:]):
        L=math.hypot(x1-x0,y1-y0); n=int(L//6)
        for i in range(n):
            t0=i*6/L; t1=min(t0+3/L,1)
            b.band([(x0+(x1-x0)*t0,y0+(y1-y0)*t0),(x0+(x1-x0)*t1,y0+(y1-y0)*t1)],0.09,0.22,"#f2f2ee")
for m in x['markings']:
    pts=m['p'][:-1] if m['p'][0]==m['p'][-1] else m['p']
    if len(pts)>=3: b.quad([(p[0],p[1],0.23) for p in pts],m['c'])
b.build("Strassenmarkierungen_Zebrastreifen",COL["01_Gelaende_Strassen"])
# Mauern/Hecken (OSM barriers)
b=B()
for bar in x['barriers']: 
    pts=bar['p']
    for (x0,y0),(x1,y1) in zip(pts,pts[1:]):
        L=math.hypot(x1-x0,y1-y0)
        if L<0.2: continue
        b.box((x0+x1)/2,(y0+y1)/2,0.45,L,bar.get('w') or 0.5,0.9,bar['c'],rot=math.atan2(y1-y0,x1-x0))
b.build("Mauern_Hecken_OSM",COL["06_Details"])
b=B()
for p in d['REAL_PIERS']:
    if len(p)>=3: b.prism(p,0,1.0,"#8f8a80","#9a958c")
b.build("Hafenmolen",COL["01_Gelaende_Strassen"])
# --- Gebaeude + Dachmosaik PNOA + Fassadendetails ---
b=B()
for bd in d['buildings']: b.prism(bd['p'],0,max(bd['h'],2.5),bd['w'],bd['c'])
b.build("Gebaeude_1727_Kataster_4563Teile",COL["02_Gebaeude"])
b=B()
for cell in x['roof']:
    pts=cell['p']
    if len(pts)>=3: b.quad([(p[0],p[1],cell['h']+0.07) for p in pts],cell['c'])
b.build("Dachmosaik_PNOA_24659Zellen",COL["02_Gebaeude"])
# Fenster, Tueren, Balkone, Fensterlaeden, Gesimse (prozedural, lokale Palette)
b=B(); SHUT=["#3f6d8e","#7a4a3a","#4a7a5c","#8e3f4a","#5c5c8e","#2f5d6d"]
nwin=ndoor=nbalc=0
for idx,bd in enumerate(d['buildings']):
    pts=bd['p']; h=max(bd['h'],2.5); floors=max(1,int(h//3))
    cx=sum(p[0] for p in pts)/len(pts); cy=sum(p[1] for p in pts)/len(pts)
    near=math.hypot(cx,cy-100)<900
    for k in range(len(pts)):
        a,c=pts[k],pts[(k+1)%len(pts)]
        dx,dy=c[0]-a[0],c[1]-a[1]; L=math.hypot(dx,dy)
        if L<2.6: continue
        ux,uy=dx/L,dy/L; nx,ny=uy,-ux
        # Normale nach aussen (weg vom Schwerpunkt)
        mx,my=(a[0]+c[0])/2,(a[1]+c[1])/2
        if (mx-cx)*nx+(my-cy)*ny<0: nx,ny=-nx,-ny
        n=int(L//2.6)
        for i in range(n):
            t=(i+0.5)/n; wx,wy=a[0]+dx*t+nx*0.06,a[1]+dy*t+ny*0.06
            for fl in range(floors):
                wz=1.1+fl*3
                if wz+1.5>h: continue
                if fl==0 and i==n//2:
                    b.quad([(wx-ux*0.55,wy-uy*0.55,0.05),(wx+ux*0.55,wy+uy*0.55,0.05),(wx+ux*0.55,wy+uy*0.55,2.25),(wx-ux*0.55,wy-uy*0.55,2.25)],random.choice(["#5a4030","#3a4a5c","#6d2f2f","#2f5d4a"]))
                    ndoor+=1; continue
                glass=random.choice(["#2c3e4a","#3a5064","#24343f","#5c7484"])
                b.quad([(wx-ux*0.55,wy-uy*0.55,wz),(wx+ux*0.55,wy+uy*0.55,wz),(wx+ux*0.55,wy+uy*0.55,wz+1.45),(wx-ux*0.55,wy-uy*0.55,wz+1.45)],glass)
                nwin+=1
                if near:
                    # Rahmen + Fensterbank
                    b.box(wx+nx*0.03,wy+ny*0.03,wz-0.06,1.3,0.12,0.1,"#e8e2d4",rot=math.atan2(uy,ux))
                    if random.random()<0.45:
                        sc=random.choice(SHUT)
                        for s in (-1,1):
                            sx,sy=wx+ux*0.85*s,wy+uy*0.85*s
                            b.quad([(sx-ux*0.28,sy-uy*0.28,wz),(sx+ux*0.28,sy+uy*0.28,wz),(sx+ux*0.28,sy+uy*0.28,wz+1.45),(sx-ux*0.28,sy-uy*0.28,wz+1.45)],sc)
                    if fl>0 and random.random()<0.22:
                        rot=math.atan2(uy,ux)
                        b.box(wx+nx*0.55,wy+ny*0.55,wz-0.12,1.9,1.1,0.12,"#9a958c",rot=rot)
                        b.box(wx+nx*1.05,wy+ny*1.05,wz+0.45,1.9,0.06,0.9,"#3c3c40",rot=rot)
                        for s in (-1,1): b.box(wx+ux*0.92*s+nx*0.55,wy+uy*0.92*s+ny*0.55,wz+0.45,0.06,1.1,0.9,"#3c3c40",rot=rot)
                        # Geranien
                        for g in range(4):
                            gx=wx+ux*(g-1.5)*0.4+nx*1.0; gy=wy+uy*(g-1.5)*0.4+ny*1.0
                            b.sphere(gx,gy,wz+0.95,0.14,random.choice(["#c23b4e","#d96a7a","#3f7a3a"]),seg=6,rings=3)
                        nbalc+=1
        if near:  # Gesims
            b.box(mx+nx*0.1,my+ny*0.1,h-0.15,L,0.25,0.3,"#ddd6c6",rot=math.atan2(uy,ux))
b.build("Fassaden_Fenster_Tueren_Balkone",COL["02_Gebaeude"])
print("Fenster",nwin,"Tueren",ndoor,"Balkone",nbalc)
# Dachdetails: Schornsteine, Antennen, Solarpanels, Klima (ortsnah, prozedural)
b=B(); nch=0
for bd in d['buildings']:
    pts=bd['p']; cx=sum(p[0] for p in pts)/len(pts); cy=sum(p[1] for p in pts)/len(pts)
    if math.hypot(cx,cy-100)>1100: continue
    area=abs(sum(pts[i][0]*pts[(i+1)%len(pts)][1]-pts[(i+1)%len(pts)][0]*pts[i][1] for i in range(len(pts)))/2)
    if area<35: continue
    h=max(bd['h'],2.5)
    if random.random()<0.55:
        b.box(cx+random.uniform(-2,2),cy+random.uniform(-2,2),h+0.55,0.55,0.55,1.1,"#a89a8a"); nch+=1
    if random.random()<0.3:
        ax,ay=cx+random.uniform(-3,3),cy+random.uniform(-3,3)
        b.cyl(ax,ay,h+1.1,0.04,2.2,"#666a6e",seg=5)
        b.box(ax,ay,h+2.0,1.1,0.05,0.05,"#666a6e",rot=random.uniform(0,3))
    if random.random()<0.16:
        b.box(cx,cy,h+0.35,2.6,1.7,0.1,"#1d3550",rot=random.uniform(0,3))
b.build("Dachdetails_Schornsteine_Antennen_Solar",COL["02_Gebaeude"])
print("Schornsteine",nch)
# Leuchtturm-Detail (weiss/rot, Galerie) am Anker
b=B(); lx,ly=d['anchors']['lighthouse']
b.cyl(lx,ly,8.5,2.6,17,"#f2f0ea",seg=14); b.cyl(lx,ly,13,2.75,1.6,"#b03a3a",seg=14)
b.cyl(lx,ly,17.4,3.1,0.5,"#3c3c40",seg=14); b.cyl(lx,ly,18.6,1.7,1.9,"#2c3e4a",seg=10)
b.cone(lx,ly,19.5,2.0,1.4,"#3c3c40",seg=10)
b.build("Leuchtturm_Faro",COL["02_Gebaeude"])
# --- Vegetation verbessert: Staemme + Kronen, Buesche, Hecken ---
b=B()
for vx,vy,rx,ry,col,t in d['veg']:
    r=max((rx+ry)/2,0.8)
    if t==1:
        h=min(4+r*1.2,14)
        b.cyl(vx,vy,h*0.28,0.16,h*0.56,"#5c4632",seg=5)
        b.cone(vx,vy,h*0.45,r,h*0.62,'#'+col,seg=7)
        b.sphere(vx,vy,h*0.82,r*0.62,'#'+col,seg=7,rings=4,sz=0.8)
    else:
        b.sphere(vx,vy,0.75,r*0.8,'#'+col,seg=6,rings=3,sz=0.65)
b.build("Vegetation_6012Baeume_3996Buesche_PNOA",COL["03_Vegetation"])
# --- Fahrzeuge, Boote ---
CARCOL=["#c0c4c8","#2c2f33","#8e1f2f","#1f4a7a","#e8e8e8","#5c6e7a","#7a1f1f","#2f5d4a","#d97a2b","#3a3a6e"]
def car(b,cx,cy,rot,col,scale=1.0,kind='car'):
    ca,sa=math.cos(rot),math.sin(rot)
    def L(dx,dy): return (cx+(dx*ca-dy*sa)*scale,cy+(dx*sa+dy*ca)*scale)
    if kind=='car':
        p=L(0,0); b.box(p[0],p[1],0.55*scale,4.3*scale,1.8*scale,0.75*scale,col,rot=rot)
        p=L(-0.2,0); b.box(p[0],p[1],1.15*scale,2.2*scale,1.65*scale,0.6*scale,"#24343f",rot=rot)
        for dx,dy in [(1.45,0.85),(1.45,-0.85),(-1.45,0.85),(-1.45,-0.85)]:
            p=L(dx,dy); b.cyl(p[0],p[1],0.34*scale,0.34*scale,0.24*scale,"#17181a",seg=8,axis='y' if abs(sa)<0.7 else 'x')
        for dy in (0.6,-0.6):
            p=L(2.16,dy); b.box(p[0],p[1],0.62*scale,0.08,0.42*scale,0.22*scale,"#f5e6b8",rot=rot)
    elif kind=='van':
        p=L(0,0); b.box(p[0],p[1],1.25*scale,5.2*scale,2.0*scale,2.3*scale,col,rot=rot)
        p=L(1.9,0); b.box(p[0],p[1],1.55*scale,1.2*scale,1.85*scale,0.8*scale,"#24343f",rot=rot)
        for dx,dy in [(1.8,0.95),(1.8,-0.95),(-1.8,0.95),(-1.8,-0.95)]:
            p=L(dx,dy); b.cyl(p[0],p[1],0.38*scale,0.38*scale,0.26*scale,"#17181a",seg=8,axis='y' if abs(sa)<0.7 else 'x')
    elif kind=='bus':
        p=L(0,0); b.box(p[0],p[1],1.55*scale,11*scale,2.55*scale,2.9*scale,col,rot=rot)
        p=L(0,1.29); b.box(p[0],p[1],2.15*scale,9.6*scale,0.06,0.95*scale,"#24343f",rot=rot)
        p=L(0,-1.29); b.box(p[0],p[1],2.15*scale,9.6*scale,0.06,0.95*scale,"#24343f",rot=rot)
        p=L(5.51,0); b.box(p[0],p[1],1.9*scale,0.06,2.2*scale,1.3*scale,"#24343f",rot=rot)
        for dx,dy in [(3.6,1.2),(3.6,-1.2),(-3.6,1.2),(-3.6,-1.2)]:
            p=L(dx,dy); b.cyl(p[0],p[1],0.5*scale,0.5*scale,0.3*scale,"#17181a",seg=9,axis='y' if abs(sa)<0.7 else 'x')
    elif kind=='scooter':
        p=L(0,0); b.box(p[0],p[1],0.55,1.7,0.45,0.6,col,rot=rot)
        p=L(-0.2,0); b.box(p[0],p[1],0.95,0.8,0.4,0.18,"#222226",rot=rot)
        for dx in (0.7,-0.7):
            p=L(dx,0); b.cyl(p[0],p[1],0.28,0.28,0.12,"#17181a",seg=8,axis='y' if abs(sa)<0.7 else 'x')
b=B(); ncars=0
# geparkte Autos entlang breiterer Strassen im Ortsbereich
for r in d['droads']:
    if r['w']<4.5: continue
    for (x0,y0),(x1,y1) in zip(r['p'],r['p'][1:]):
        L=math.hypot(x1-x0,y1-y0)
        if L<14: continue
        mx,my=(x0+x1)/2,(y0+y1)/2
        if math.hypot(mx,my-100)>1500: continue
        if random.random()>0.42: continue
        rot=math.atan2(y1-y0,x1-x0); nx,ny=-math.sin(rot),math.cos(rot)
        side=random.choice([-1,1]); off=(r['w']/2-1.1)*side
        car(b,mx+nx*off,my+ny*off,rot if side>0 else rot+math.pi,random.choice(CARCOL),
            kind='van' if random.random()<0.14 else ('scooter' if random.random()<0.1 else 'car'))
        ncars+=1
print("Fahrzeuge Strasse",ncars)
# Wohnmobile an echten Stellplatz-Positionen (DETAIL_RECTS wohnmobil) + Boote
for r in x['rects']:
    if r['kind']=='wohnmobil':
        car(b,r['x'],r['y'],math.radians(r['rot']),random.choice(["#e8e8e8","#d8dde2","#c8cfd6"]),kind='van')
    elif r['kind']=='bank':
        b.box(r['x'],r['y'],0.45,1.9,0.55,0.12,"#8a6a48",rot=math.radians(r['rot']))
        b.box(r['x'],r['y'],0.85,1.9,0.1,0.5,"#7a5c3e",rot=math.radians(r['rot']))
# Bus am Busbahnhof Monbus
mb=d['anchors']['monbus']; car(b,mb[0]+6,mb[1]-4,math.radians(90),"#e8eef2",kind='bus')
b.build("Fahrzeuge_Autos_Wohnmobile_Bus",COL["04_Fahrzeuge_Boote"])
# Boote im Hafen (echte Positionen) + weitere an Molen
b=B(); nboats=0
def boat(b,cx,cy,rot,col,scale=1.0):
    ca,sa=math.cos(rot),math.sin(rot)
    def L(dx,dy,z): return (cx+(dx*ca-dy*sa)*scale,cy+(dx*sa+dy*ca)*scale,z*scale)
    hull=[L(-3.2,-1.1,0.2),L(2.2,-1.1,0.2),L(3.6,0,0.5),L(2.2,1.1,0.2),L(-3.2,1.1,0.2)]
    top=[(p[0],p[1],p[2]+0.9*scale) for p in hull]
    for k in range(5):
        k2=(k+1)%5; b.quad([hull[k],hull[k2],top[k2],top[k]],col)
    b.quad(top,"#e8e2d4")
    p=L(-0.6,0,1.7); b.box(p[0],p[1],p[2],1.8*scale,1.5*scale,1.3*scale,"#f0ede6",rot=rot)
    p=L(-0.6,0,2.15); b.box(p[0],p[1],p[2],1.7*scale,1.55*scale,0.5*scale,"#24343f",rot=rot)
    p=L(1.2,0,3.0); b.cyl(p[0],p[1],p[2],0.06,3.6*scale,"#6d5c48",seg=5)
    for dx in (-2.6,-1.8,0.4,1.6):
        for dy in (-1.15,1.15):
            p=L(dx,dy,0.75); b.sphere(p[0],p[1],p[2],0.22*scale,"#d96a2b",seg=6,rings=3)
for r in x['rects']:
    if r['kind']=='boot':
        boat(b,r['x'],r['y'],math.radians(r['rot']),random.choice(["#2f5d8e","#8e2f2f","#2f7a5c","#e0e4e8","#1f3a5c"]),scale=random.uniform(0.8,1.5)); nboats+=1
print("Boote",nboats)
b.build("Boote_Hafen_30",COL["04_Fahrzeuge_Boote"])
# --- Personen & Tiere ---
SKIN=["#e8b898","#c98a5e","#8a5c3e","#f0c8a8"]; CLOTH=["#c23b4e","#2f5d8e","#3f7a3a","#e8a13a","#6e4a8e","#e8e2d4","#222226","#2ba8a0","#d96a2b"]
def person(b,cx,cy,rot=0,pilgrim=False,sitting=False,scale=1.0):
    cloth=random.choice(CLOTH); pants=random.choice(["#2c3440","#5c4a3a","#3a4a3a","#222226"])
    if sitting:
        b.box(cx,cy,0.75*scale,0.42*scale,0.3*scale,0.75*scale,cloth,rot=rot)
        b.sphere(cx,cy,1.42*scale,0.17*scale,random.choice(SKIN),seg=7,rings=4)
        ca,sa=math.cos(rot),math.sin(rot)
        for s in (-1,1):
            b.box(cx+ca*0.35-sa*0.14*s,cy+sa*0.35+ca*0.14*s,0.45*scale,0.65*scale,0.16*scale,0.16*scale,pants,rot=rot)
    else:
        for s in (-1,1):
            ca,sa=math.cos(rot),math.sin(rot)
            b.box(cx-sa*0.13*s,cy+ca*0.13*s,0.45*scale,0.17*scale,0.2*scale,0.9*scale,pants,rot=rot)
            b.box(cx+ca*0.08-sa*0.32*s,cy+sa*0.08+ca*0.32*s,1.12*scale,0.14*scale,0.16*scale,0.72*scale,cloth,rot=rot)
        b.box(cx,cy,1.22*scale,0.44*scale,0.3*scale,0.72*scale,cloth,rot=rot)
        b.sphere(cx,cy,1.78*scale,0.17*scale,random.choice(SKIN),seg=7,rings=4)
        if random.random()<0.5: b.cyl(cx,cy,1.92*scale,0.2*scale,0.1*scale,random.choice(CLOTH),seg=7)
        if pilgrim:
            ca,sa=math.cos(rot),math.sin(rot)
            b.box(cx-ca*0.32,cy-sa*0.32,1.25*scale,0.3*scale,0.48*scale,0.75*scale,random.choice(CLOTH),rot=rot)
            b.cyl(cx+ca*0.35-sa*0.35,cy+sa*0.35+ca*0.35,0.8*scale,0.03,1.6*scale,"#6d5c48",seg=5)
b=B(); npers=0
A=d['anchors']
spots=[('wfb',14,18,True),('titanic',6,10,False),('etel',8,8,True),('centolo',12,14,False),('galeria',7,8,True),
       ('canario',8,8,False),('mercado',10,10,False),('lonja',12,16,False),('plaza',14,20,True),('harbor',10,30,False),
       ('lighthouse',8,16,True),('km0',6,8,True),('langosteira',10,40,True),('church',6,10,False),('castle',5,12,False),
       ('monbus',6,8,True),('cruzbaixar',5,8,True),('ribeira',10,24,False),('emigrante',5,8,False)]
for name,n,rad,pilg in spots:
    ax,ay=A[name]
    for i in range(n):
        px,py=ax+random.gauss(0,rad/2.2),ay+random.gauss(0,rad/2.2)
        person(b,px,py,random.uniform(0,6.28),pilgrim=pilg and random.random()<0.6,
               sitting=random.random()<0.28,scale=random.uniform(0.92,1.05)); npers+=1
# Pilger auf dem Weg Kap/Ortskern (entlang Strassen)
for r in d['droads']:
    if r['w']<3.5: continue
    for (x0,y0),(x1,y1) in zip(r['p'],r['p'][1:]):
        if random.random()>0.05: continue
        mx,my=(x0+x1)/2,(y0+y1)/2
        if math.hypot(mx,my-100)>2600: continue
        person(b,mx+random.uniform(-2,2),my+random.uniform(-2,2),math.atan2(y1-y0,x1-x0),pilgrim=random.random()<0.7); npers+=1
print("Personen",npers)
b.build("Personen_Pilger_Einheimische_Fischer",COL["05_Personen_Tiere"])
b=B(); ncat=ndog=ngull=0
def cat(b,cx,cy,rot):
    col=random.choice(["#2c2c30","#e8e2d4","#c97a3a","#8a8a8e","#5c4632"])
    b.box(cx,cy,0.28,0.55,0.24,0.3,col,rot=rot); ca,sa=math.cos(rot),math.sin(rot)
    b.sphere(cx+ca*0.36,cy+sa*0.36,0.42,0.14,col,seg=6,rings=3)
    for s in (-1,1): b.cone(cx+ca*0.36-sa*0.08*s,cy+sa*0.36+ca*0.08*s,0.52,0.05,0.12,col,seg=4)
    b.cyl(cx-ca*0.4,cy-sa*0.4,0.45,0.035,0.5,col,seg=5)
def dog(b,cx,cy,rot):
    col=random.choice(["#8a6a48","#2c2c30","#e8e2d4","#b08a5c"])
    b.box(cx,cy,0.45,0.85,0.34,0.42,col,rot=rot); ca,sa=math.cos(rot),math.sin(rot)
    b.box(cx+ca*0.55,cy+sa*0.55,0.62,0.34,0.28,0.3,col,rot=rot)
    for dx,dy in [(0.3,0.13),(0.3,-0.13),(-0.3,0.13),(-0.3,-0.13)]:
        b.box(cx+ca*dx-sa*dy,cy+sa*dx+ca*dy,0.18,0.11,0.11,0.36,col,rot=rot)
    b.cyl(cx-ca*0.55,cy-sa*0.55,0.62,0.04,0.45,col,seg=5)
for name in ['wfb','plaza','harbor','lonja','mercado','centolo','galeria','canario','langosteira','church']:
    ax,ay=A[name]
    for i in range(4):
        cat(b,ax+random.gauss(0,14),ay+random.gauss(0,14),random.uniform(0,6.28)); ncat+=1
    for i in range(3):
        dog(b,ax+random.gauss(0,16),ay+random.gauss(0,16),random.uniform(0,6.28)); ndog+=1
# Moewen ueber Hafen/Kueste/Kap
for cx0,cy0,rad,n in [(190,-20,260,34),(-719,-2776,320,22),(-4,1342,300,14),(0,300,500,16)]:
    for i in range(n):
        gx,gy=cx0+random.gauss(0,rad/2),cy0+random.gauss(0,rad/2); gz=random.uniform(14,42); rot=random.uniform(0,6.28)
        ca,sa=math.cos(rot),math.sin(rot)
        b.sphere(gx,gy,gz,0.32,"#f2f2f0",seg=6,rings=3,sz=0.7)
        for s in (-1,1):
            b.quad([(gx,gy,gz),(gx-ca*0.5-sa*1.25*s,gy-sa*0.5+ca*1.25*s,gz+0.35),(gx-ca*0.85-sa*0.25*s,gy-sa*0.85+ca*0.25*s,gz)],"#dfe3e6")
        ngull+=1
print("Katzen",ncat,"Hunde",ndog,"Moewen",ngull)
b.build("Tiere_Katzen_Hunde_Moewen",COL["05_Personen_Tiere"])
# Strassenlaternen + Poller (ortsnah entlang Strassen)
b=B(); nlamp=0
for r in d['droads']:
    if r['w']<4: continue
    for (x0,y0),(x1,y1) in zip(r['p'],r['p'][1:]):
        L=math.hypot(x1-x0,y1-y0)
        if L<25: continue
        mx,my=(x0+x1)/2,(y0+y1)/2
        if math.hypot(mx,my-100)>1300: continue
        rot=math.atan2(y1-y0,x1-x0); nx,ny=-math.sin(rot),math.cos(rot)
        lx,ly=mx+nx*(r['w']/2+0.6),my+ny*(r['w']/2+0.6)
        b.cyl(lx,ly,2.6,0.09,5.2,"#3c4248",seg=6)
        b.box(lx-nx*0.7,ly-ny*0.7,5.25,1.5,0.18,0.14,"#3c4248",rot=rot+math.pi/2)
        b.sphere(lx-nx*1.35,ly-ny*1.35,5.15,0.22,"#f5e6b8",seg=6,rings=3); nlamp+=1
for r in x['discs']:
    b.cyl(r['x'],r['y'],r['h']/2,r['r'],r['h'],r['c'],seg=8)
print("Laternen",nlamp)
b.build("Strassenlaternen_Poller",COL["06_Details"])
# --- Innenraeume (Rekonstruktion, keine vermessenen Plaene) ---
def transform(b,ox,oy,rot):
    ca,sa=math.cos(rot),math.sin(rot)
    b.v=[(ox+vx*ca-vy*sa,oy+vx*sa+vy*ca,vz) for vx,vy,vz in b.v]
def room(b,W,D,H,wall="#e8ddc8",floor="#8a6a48",accent="#7a4a3a"):
    b.box(0,0,-0.06,W,D,0.12,floor)
    # Dielen
    for i in range(int(D//0.9)):
        b.box(0,-D/2+0.45+i*0.9,0.01,W,0.06,0.02,"#75582e")
    b.box(0,D/2,H/2,W,0.18,H,wall)          # Rueckwand
    b.box(-W/2,0,H/2,0.18,D,H,wall); b.box(W/2,0,H/2,0.18,D,H,wall)
    b.box(0,-D/2,0.45,W,0.18,0.9,accent)    # Front niedrig (Schnittansicht)
    for sx in (-W/2+0.4,W/2-0.4): b.box(sx,-D/2,H/2,0.35,0.2,H,accent)
    b.box(0,-D/2,H-0.25,W,0.2,0.5,accent)
    for i in range(5):  # Deckenbalken
        b.box(-W/2+ (i+0.5)*W/5,0,H-0.12,0.22,D,0.24,"#5c4632")
def table(b,cx,cy,rot=0,round_=False,col="#7a5c3e",s=1.0):
    if round_: b.cyl(cx,cy,0.74,0.55*s,0.06,col,seg=10); b.cyl(cx,cy,0.37,0.06,0.74,"#3c3c40",seg=6)
    else:
        b.box(cx,cy,0.74,1.25*s,0.85*s,0.07,col,rot=rot)
        ca,sa=math.cos(rot),math.sin(rot)
        for dx,dy in [(0.55,0.35),(0.55,-0.35),(-0.55,0.35),(-0.55,-0.35)]:
            b.box(cx+(dx*ca-dy*sa)*s,cy+(dx*sa+dy*ca)*s,0.37,0.07,0.07,0.74,"#5c4632",rot=rot)
def chair(b,cx,cy,rot=0,col="#6d4c34"):
    ca,sa=math.cos(rot),math.sin(rot)
    b.box(cx,cy,0.47,0.46,0.44,0.06,col,rot=rot)
    b.box(cx-ca*0.22,cy-sa*0.22,0.82,0.06,0.44,0.72,col,rot=rot)
    for dx,dy in [(0.19,0.18),(0.19,-0.18),(-0.19,0.18),(-0.19,-0.18)]:
        b.box(cx+dx*ca-dy*sa,cy+dx*sa+dy*ca,0.23,0.05,0.05,0.46,"#4a3826",rot=rot)
def stool(b,cx,cy,col="#8e3f4a"):
    b.cyl(cx,cy,0.78,0.19,0.09,col,seg=9); b.cyl(cx,cy,0.39,0.05,0.78,"#3c3c40",seg=6)
    b.cyl(cx,cy,0.04,0.24,0.05,"#3c3c40",seg=9)
def counter(b,cx,cy,length,rot=0,col="#5c4030",top="#a87f52"):
    b.box(cx,cy,0.55,length,0.72,1.1,col,rot=rot)
    b.box(cx,cy,1.14,length+0.25,0.92,0.08,top,rot=rot)
    ca,sa=math.cos(rot),math.sin(rot)
    for i in range(int(length//1.1)):
        dx=-length/2+0.6+i*1.1
        b.box(cx+dx*ca+sa*0.38,cy+dx*sa-ca*0.38,0.55,0.85,0.05,0.85,"#6d4c34",rot=rot)
def shelf_bottles(b,cx,cy,cz,length,rot=0,rows=3):
    ca,sa=math.cos(rot),math.sin(rot)
    for r in range(rows):
        z=cz+r*0.62
        b.box(cx,cy,z,length,0.3,0.06,"#5c4632",rot=rot)
        n=int(length//0.24)
        for i in range(n):
            dx=-length/2+0.15+i*0.24
            bx,by=cx+dx*ca,cy+dx*sa
            b.cyl(bx,by,z+0.2,0.055,0.34,random.choice(["#2f5d3a","#6d3a1f","#8e6a1f","#3a4a6e","#7a1f2f","#d8cfae"]),seg=6)
            b.cyl(bx,by,z+0.43,0.022,0.14,"#3a2c1c",seg=5)
def shelf_books(b,cx,cy,cz,length,rot=0,rows=4):
    ca,sa=math.cos(rot),math.sin(rot)
    for r in range(rows):
        z=cz+r*0.52
        b.box(cx,cy,z,length,0.32,0.05,"#5c4632",rot=rot)
        dx=-length/2+0.1
        while dx<length/2-0.1:
            w=random.uniform(0.035,0.075); hh=random.uniform(0.28,0.42)
            bx,by=cx+(dx+w/2)*ca,cy+(dx+w/2)*sa
            b.box(bx,by,z+hh/2+0.03,w,0.24,hh,random.choice(CLOTH+["#e8ddc8","#8a6a48"]),rot=rot)
            dx+=w+0.012
def pendant(b,cx,cy,cz=3.0):
    b.cyl(cx,cy,cz+0.45,0.02,0.9,"#222226",seg=5)
    b.cone(cx,cy,cz-0.28,0.3,0.3,"#2f2f36",seg=9)
    b.sphere(cx,cy,cz-0.34,0.09,"#ffd98a",seg=7,rings=4)
def plant(b,cx,cy,s=1.0):
    b.cyl(cx,cy,0.28*s,0.3*s,0.56*s,"#a85c3a",seg=8)
    b.sphere(cx,cy,0.95*s,0.45*s,"#3f7a3a",seg=7,rings=4,sz=1.15)
def people_in(b,spots,pilgrim=False):
    for cx,cy,rot,sit in spots: person(b,cx,cy,rot,pilgrim=pilgrim,sitting=sit)
def text_obj(txt,ox,oy,oz,rot,size,col,collection_):
    cu=bpy.data.curves.new(txt,'FONT'); cu.body=txt; cu.size=size; cu.align_x='CENTER'; cu.align_y='CENTER'
    ob=bpy.data.objects.new("Schild_"+txt[:24],cu)
    ca,sa=math.cos(rot),math.sin(rot)
    ob.location=(ox,oy,oz); ob.rotation_euler=(math.radians(90),0,rot)
    m=bpy.data.materials.new("Text_"+txt[:12]); m.use_nodes=True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=srgb(col)
    cu.materials.append(m); collection_.objects.link(ob); return ob
VENUES={}
def venue(name,anchor_key,rot,build_fn,W,D,H):
    col=collection("Innenraum_"+name,COL_IN)
    b=B(); build_fn(b,W,D,H)
    ax,ay=A[anchor_key]; transform(b,ax,ay,rot)
    ob=b.build("Innenraum_"+name+"_Moebel",col)
    # eigene Szene
    sc=bpy.data.scenes.new("Innen_"+name)
    sc.collection.children.link(col)
    sc.world=world
    # Kamera + Licht in Szene
    cam_data=bpy.data.cameras.new("Cam_"+name); cam_data.clip_end=500
    cam=bpy.data.objects.new("Cam_"+name,cam_data)
    ca,sa=math.cos(rot),math.sin(rot)
    cam.location=(ax+ (0*ca-(-D*1.15)*sa), ay+(0*sa+(-D*1.15)*ca), H*1.5)
    tgt=Vector((ax,ay,1.2)); cam.rotation_euler=(tgt-Vector(cam.location)).to_track_quat('-Z','Y').to_euler()
    sc.collection.objects.link(cam); sc.camera=cam
    ld=bpy.data.lights.new("Licht_"+name,'POINT'); ld.energy=900
    lo=bpy.data.objects.new("Licht_"+name,ld); lo.location=(ax,ay,H-0.4); sc.collection.objects.link(lo)
    VENUES[name]=(col,ax,ay,rot,W,D,H)
    return col
# World Family Bar - am detailreichsten (Hippie-Ambiente, Live-Musik, Bingo/Karaoke,
# vegane Kueche, Wandmalerei, Terrasse; oeffentliche Beschreibungen)
def build_wfb(b,W,D,H):
    room(b,W,D,H,wall="#f0e2c8",floor="#8a6a48",accent="#8e3f4a")
    # Wandmalerei Regenbogen + Sonne an Rueckwand
    for i,col in enumerate(["#c23b4e","#d97a2b","#e8c53a","#3f7a3a","#2f5d8e","#6e4a8e"]):
        b.box(-3.6,D/2-0.12,2.55-i*0.17,4.6,0.05,0.16,col)
    b.cyl(3.4,D/2-0.14,2.7,0.55,0.06,"#e8c53a",seg=14,axis='y')
    for i in range(8):
        a=i*math.pi/4; b.box(3.4+math.cos(a)*0.85,D/2-0.14,2.7+math.sin(a)*0.85,0.5,0.05,0.09,"#e8a13a",rot=a)
    # Theke L-Form + Rueckregale Flaschen/Glaeser + Zapfhaehne + Kaffeemaschine
    counter(b,-1.6,2.6,7.6); counter(b,2.55,0.9,3.4,rot=math.pi/2)
    shelf_bottles(b,-1.6,D/2-0.35,1.55,7.4,rows=3)
    for i in range(4):
        tx=-3.6+i*0.55; b.cyl(tx,2.95,1.32,0.045,0.32,"#c8ccd0",seg=6)
        b.box(tx,2.78,1.46,0.07,0.3,0.07,"#aab0b6")
        b.box(tx,2.66,1.3,0.09,0.09,0.2,random.choice(CLOTH))
    b.box(1.6,3.05,1.42,1.1,0.55,0.5,"#3c4248"); b.box(1.6,2.76,1.3,0.9,0.06,0.28,"#c8ccd0")
    for i in range(10): b.cyl(-4.6+i*0.62,2.25,1.24,0.055,0.13,"#dfe8ec",seg=7)
    for i in range(6): stool(b,-4.4+i*1.15,1.55,col=random.choice(["#8e3f4a","#2f5d8e","#3f7a3a"]))
    # Kueche offen rechts hinten: Herd, Toepfe, Regal Teller/Gemuese
    b.box(4.35,3.1,0.5,2.6,1.1,1.0,"#b8bcc0"); b.box(4.35,3.1,1.03,2.6,1.1,0.06,"#3c3c40")
    for dx,dy in [(-0.7,-0.25),(0.1,0.25),(0.75,-0.2)]:
        b.cyl(4.35+dx,3.1+dy,1.18,0.24,0.24,"#6e747a",seg=9)
    shelf_bottles(b,4.35,D/2-0.35,1.7,2.4,rows=2)
    for i in range(14):
        b.sphere(3.4+i*0.16,2.62,1.18,0.075,random.choice(["#c23b4e","#3f7a3a","#e8a13a","#7a4a8e"]),seg=6,rings=3)
    # Tische/Stuehle, Sofaecke, Buehne + Karaoke-Screen + Bingo-Tafel
    for cx,cy in [(-4.2,-0.6),(-1.8,-1.0),(0.7,-0.7),(-3.2,-3.0),(-0.4,-3.2),(2.2,-2.8)]:
        table(b,cx,cy,round_=random.random()<0.5)
        for a in (0.4,2.2,3.6,5.4):
            if random.random()<0.85: chair(b,cx+math.cos(a)*0.95,cy+math.sin(a)*0.85,rot=a+math.pi)
        b.cyl(cx+0.2,cy+0.15,0.83,0.05,0.16,"#d97a2b",seg=6)
        b.cyl(cx-0.25,cy-0.1,0.82,0.11,0.03,"#f2f0ea",seg=9)
    b.box(4.7,-3.1,0.42,2.6,1.0,0.55,"#7a3a5c"); b.box(4.7,-3.62,0.85,2.6,0.28,0.95,"#8e4668")
    for i,col in enumerate(["#e8c53a","#2ba8a0","#c23b4e"]): b.box(3.95+i*0.75,-3.45,0.78,0.55,0.18,0.5,col)
    b.box(4.9,0.2,0.22,2.2,3.4,0.44,"#4a3826")  # Buehne
    b.box(5.85,0.2,1.85,0.1,2.5,1.5,"#14181f"); b.box(5.79,0.2,1.85,0.04,2.3,1.32,"#2ba8a0")
    b.cyl(4.9,0.2,0.95,0.05,1.0,"#222226",seg=6); b.sphere(4.9,0.2,1.52,0.11,"#3c3c40",seg=7,rings=4)
    # Gitarre + Cajon + Klavier-Ecke (Live-Musik)
    b.sphere(4.35,-1.15,0.75,0.34,"#b07a42",seg=8,rings=4,sz=1.25)
    b.box(4.35,-1.15,1.35,0.09,0.07,0.85,"#6d4c34")
    b.box(5.35,-1.2,0.28,0.5,0.5,0.56,"#a87f52")
    b.box(-5.35,-3.3,0.75,0.65,1.5,1.5,"#2c2226")
    for i in range(14): b.box(-5.0,-3.95+i*0.1,0.78,0.32,0.085,0.04,"#f2f0ea")
    # Bingo-Tafel + Discokugel Regenbogen + Lichterketten + Pflanzen + Poster
    b.box(-5.85,1.4,2.1,0.08,2.2,1.5,"#1f3a2f")
    for r in range(5):
        for c_ in range(9):
            b.cyl(-5.8,0.55+c_*0.21,1.55+r*0.27,0.075,0.04,random.choice(["#f2f0ea","#e8c53a","#c23b4e"]),seg=8,axis='x')
    for i,col in enumerate(["#c23b4e","#d97a2b","#e8c53a","#3f7a3a","#2f5d8e","#6e4a8e"]):
        b.sphere(0,-0.8,3.25,0.42-i*0.045,col,seg=10,rings=5)
    b.cyl(0,-0.8,3.85,0.025,0.5,"#222226",seg=5)
    for row_y in (-2.6,0.6):
        for i in range(16):
            lx=-5.4+i*0.72; lz=3.35-math.sin(i/15*math.pi)*0.35
            b.sphere(lx,row_y,lz,0.06,random.choice(["#ffd98a","#ff9a7a","#9ad8ff","#ffb8d8"]),seg=6,rings=3)
    for cx,cy in [(-5.5,-4.2),(5.5,3.9),(-5.6,3.9),(1.2,-4.25)]: plant(b,cx,cy,1.15)
    for cx,cz,col in [(-4.6,2.2,"#2ba8a0"),(0.8,2.35,"#e8a13a"),(5.0,2.5,"#c23b4e")]:
        b.box(cx,D/2-0.11,cz,1.15,0.04,1.5,col)
    for cx,cy in [(-3.5,0.2),(0.5,-1.8),(3.8,-2.2),(-1.5,-3.6)]: pendant(b,cx,cy,3.15)
    # Handwerks-Regal (Kunsthandwerk) + Buecher/Pilger-Notizen
    shelf_books(b,-5.72,-1.6,0.65,2.6,rot=math.pi/2,rows=3)
    for i in range(8):
        b.box(-5.72,-2.6+i*0.28,2.35,0.22,0.2,0.3,random.choice(CLOTH))
    people_in(b,[(-3.4,1.55,3.1,True),(-1.2,1.55,3.0,True),(-4.2,-1.55,0,True),(-1.8,-0.1,3.1,True),
                 (0.7,-1.6,0.2,True),(-0.4,-2.3,3.1,True),(2.2,-1.9,0,True),(4.9,0.9,4.7,False),
                 (-1.6,3.35,3.14,False),(4.35,2.25,3.14,False)],pilgrim=True)
    cat(b,3.1,-3.9,0.7); dog(b,-4.9,-2.2,1.2)
def build_titanic(b,W,D,H):
    room(b,W,D,H,wall="#24344a",floor="#3a2e28",accent="#16222f")
    counter(b,-2.2,2.4,6.4,col="#2c2118",top="#6d4c34")
    shelf_bottles(b,-2.2,D/2-0.35,1.6,6.2,rows=3)
    for i in range(5): stool(b,-4.6+i*1.2,1.5,col="#1f3a5c")
    # Tanzflaeche + DJ + Licht
    for ix in range(6):
        for iy in range(5):
            b.box(1.2+ix*0.85,-2.6+iy*0.85,0.03,0.8,0.8,0.05,random.choice(["#1d3550","#2ba8a0","#6e2f5c","#24344a"]))
    b.box(5.2,-0.5,0.6,1.1,3.2,1.2,"#14181f")
    for i in range(6): b.cyl(5.2,-1.7+i*0.5,1.28,0.16,0.06,"#0c0e12",seg=10)
    for cx,cy,col in [(1.5,-2.5,"#2ba8f0"),(3.5,0.5,"#e83a8e"),(0.5,1.5,"#e8c53a")]:
        b.cone(cx,cy,H-0.9,0.55,0.7,col,seg=9); b.sphere(cx,cy,H-0.95,0.16,"#ffffff",seg=7,rings=4)
    b.sphere(3.0,-0.8,3.1,0.45,"#c8ccd0",seg=11,rings=6)
    # Billard + Tischkicker + Sitzecken
    b.box(-3.6,-1.4,0.82,2.85,1.6,0.16,"#1f6d4a"); b.box(-3.6,-1.4,0.45,2.7,1.45,0.7,"#4a2e1c")
    for i in range(10):
        b.sphere(-4.5+random.uniform(0,1.8),-1.9+random.uniform(0,1.0),0.95,0.06,random.choice(CLOTH+["#f2f0ea"]),seg=6,rings=3)
    b.box(-3.6,-3.6,0.85,1.5,1.05,0.22,"#2f5d3a")
    for i in range(4): b.cyl(-4.15+i*0.37,-3.6,1.0,0.025,1.15,"#c8ccd0",seg=5,axis='y')
    for cx,cy in [(-5.2,0.2),(0.2,-3.8),(5.4,2.8)]:
        table(b,cx,cy,round_=True,col="#2c2118")
        for a in (0.5,2.6,4.4): chair(b,cx+math.cos(a)*0.9,cy+math.sin(a)*0.85,rot=a+math.pi,col="#24344a")
    # Schiff/Deko: Bullaugen, Rettungsring, Anker
    for i in range(4):
        b.cyl(-4.5+i*2.6,D/2-0.12,2.75,0.42,0.07,"#b08a3a",seg=14,axis='y')
        b.cyl(-4.5+i*2.6,D/2-0.13,2.75,0.34,0.08,"#7ab8d8",seg=14,axis='y')
    b.cyl(5.85,3.2,2.4,0.5,0.16,"#e8e2d4",seg=14,axis='x')
    for a in (0.8,2.4,4.0,5.6): b.box(5.85,3.2+math.cos(a)*0.5,2.4+math.sin(a)*0.5,0.18,0.28,0.28,"#c23b2f",rot=a)
    people_in(b,[(-3.4,1.5,3.1,True),(-1.0,1.5,3.1,True),(2.2,-1.2,0.6,False),(3.4,-0.2,2.4,False),
                 (1.8,0.4,4.0,False),(-2.4,-1.4,4.7,False),(-2.2,3.3,3.14,False),(5.2,-0.5,4.7,False)])
def build_etel(b,W,D,H):
    room(b,W,D,H,wall="#f2e8d8",floor="#9a7a52",accent="#5c7a4a")
    # winziger Tresen + Kueche dahinter, Waende voller Konserven (Repsol-Beschreibung)
    counter(b,-0.9,1.55,3.4,col="#6d4c34",top="#c8a876")
    b.box(-0.9,2.75,0.5,3.6,0.9,1.0,"#b8bcc0")
    for dx in (-1.0,0,1.0): b.cyl(-0.9+dx,2.75,1.12,0.26,0.22,"#6e747a",seg=9)
    shelf_bottles(b,-0.9,D/2-0.32,1.55,3.8,rows=4)
    shelf_bottles(b,-W/2+0.32,0.4,0.8,4.6,rot=math.pi/2,rows=5)
    shelf_bottles(b,W/2-0.32,0.4,0.8,4.6,rot=math.pi/2,rows=5)
    # Brot-Regal (Panaderia German) + Kaese/Wein
    for r in range(3):
        b.box(1.75,2.1,0.75+r*0.5,1.7,0.5,0.06,"#8a6a48")
        for i in range(5):
            b.sphere(1.15+i*0.3,2.1,0.92+r*0.5,0.15,"#c9974f",seg=7,rings=3,sz=0.65)
    b.box(1.75,1.35,0.55,1.7,0.8,1.1,"#dfe8ec")
    for i in range(8): b.box(1.15+(i%4)*0.38,1.35,0.95+(i//4)*0.32,0.3,0.42,0.22,random.choice(["#e8c53a","#f0e2b8","#d97a2b"]))
    # oben: zwei Tische + Fensterbarra 3 Plaetze (als Zwischengeschoss angedeutet)
    b.box(0,-2.15,2.02,W-0.4,2.2,0.14,"#8a6a48")
    for sx in (-W/2+0.5,W/2-0.5): b.box(sx,-2.15,1.0,0.22,0.22,2.0,"#5c4632")
    for cx in (-1.5,0.6):
        table(b,cx,-2.5,s=0.85)
        chair(b,cx-0.85,-2.5,rot=1.57); chair(b,cx+0.85,-2.5,rot=-1.57)
    b.box(0,-3.35,2.85,3.4,0.4,0.08,"#a87f52")
    for i in range(3): stool(b,-1.1+i*1.1,-2.95)
    # Treppe
    for i in range(7): b.box(2.35,-0.9+i*0.28,0.28+i*0.27,0.85,0.3,0.09,"#8a6a48")
    table(b,-1.7,-1.7,s=0.9); chair(b,-2.55,-1.7,rot=1.57); chair(b,-0.85,-1.7,rot=-1.57)
    pendant(b,-0.9,0.4,3.1); pendant(b,0,-2.4,3.6)
    people_in(b,[(-1.7,0.85,3.1,True),(-0.2,0.85,3.1,True),(-0.9,2.15,3.14,False),(-1.5,-3.35,0,True),(0.6,-1.65,3.1,True)])
def build_centolo(b,W,D,H):
    room(b,W,D,H,wall="#eef0ea",floor="#7a8a92",accent="#1f4a6e")
    counter(b,-3.4,2.7,5.6,col="#3a4a52",top="#c8ccd0")
    shelf_bottles(b,-3.4,D/2-0.35,1.6,5.4,rows=3)
    for i in range(4): stool(b,-5.4+i*1.3,1.85,col="#1f4a6e")
    # Comedor: weiss gedeckte Tische, grosse Fenster zum Hafen (Front)
    for cx,cy in [(-4.4,-0.4),(-1.6,-0.7),(1.4,-0.5),(4.3,-0.7),(-3.2,-3.1),(0,-3.3),(3.2,-3.1)]:
        table(b,cx,cy,s=1.15,col="#5c4632")
        b.box(cx,cy,0.79,1.35,0.95,0.03,"#f6f4ee")
        for a in (0,1.57,3.14,4.71):
            chair(b,cx+math.cos(a)*1.0,cy+math.sin(a)*0.78,rot=a+math.pi,col="#3a4a52")
        b.cyl(cx,cy,0.92,0.16,0.05,"#c23b2f",seg=9)  # Centolla-Platte
        for i in range(6):
            a=i*1.05; b.cyl(cx+math.cos(a)*0.28,cy+math.sin(a)*0.2,0.86,0.03,0.3,"#a83a2f",seg=5,axis='x')
    # Aquarium/Marisco-Vitrine + Weinregal + Bilder Hafen
    b.box(4.6,2.9,0.85,3.2,0.9,1.7,"#9fd4e8"); b.box(4.6,2.9,1.75,3.3,1.0,0.1,"#3a4a52")
    for i in range(10):
        b.sphere(3.4+i*0.27,2.9,0.75,0.13,random.choice(["#c23b2f","#3a2c22","#d97a2b"]),seg=6,rings=3,sz=0.6)
    shelf_bottles(b,5.85,0.6,0.7,3.6,rot=math.pi/2,rows=4)
    for cx in (-1.5,1.8):
        b.box(cx,D/2-0.11,2.6,2.2,0.05,1.25,"#7ab8d8"); b.box(cx,D/2-0.13,2.35,2.0,0.04,0.4,"#1d5f7a")
    pendant(b,-2.5,-1.8,3.2); pendant(b,2.5,-1.8,3.2); pendant(b,0,1.2,3.2)
    people_in(b,[(-4.4,-1.5,0,True),(-1.6,0.35,3.1,True),(1.4,-1.55,0,True),(3.2,-2.25,3.1,True),
                 (-3.4,3.5,3.14,False),(0,-2.25,3.1,True)])
def build_galeria(b,W,D,H):
    room(b,W,D,H,wall="#e6dcc4",floor="#7a5c3e",accent="#6d3a2f")
    counter(b,-2.6,2.5,5.2,col="#4a3426",top="#8a6a48")
    shelf_bottles(b,-2.6,D/2-0.35,1.6,5.0,rows=2)
    shelf_books(b,-2.6,D/2-0.35,2.95,5.0,rows=1)
    for i in range(4): stool(b,-4.4+i*1.25,1.65,col="#6d3a2f")
    # Bibliothek + Sammlungen: Regale, Postkarten/Fotos, Uhren, Schallplatten, Hexen/Muscheln
    shelf_books(b,-W/2+0.35,-0.6,0.55,5.4,rot=math.pi/2,rows=5)
    shelf_books(b,W/2-0.35,0.8,0.55,4.2,rot=math.pi/2,rows=5)
    for i in range(26):
        px=-4.8+ (i%13)*0.8; pz=2.15+(i//13)*0.75
        b.box(px,D/2-0.12,pz,0.62,0.04,0.5,random.choice(CLOTH+["#f2f0ea","#7ab8d8"]))
    for i in range(7):
        b.cyl(5.85,-2.6+i*0.75,2.5,0.3,0.05,"#222226",seg=14,axis='x')
        b.cyl(5.84,-2.6+i*0.75,2.5,0.1,0.06,random.choice(CLOTH),seg=10,axis='x')
    for i in range(6):
        hx=-4.6+i*1.7
        b.cone(hx,-3.55,2.65,0.2,0.42,"#2c2226",seg=8); b.cyl(hx,-3.55,2.62,0.3,0.04,"#2c2226",seg=10)
        b.cyl(hx,-3.55,3.25,0.025,0.55,"#6d5c48",seg=5)
        b.sphere(hx+0.7,-3.55,2.5,0.17,"#f0e2c8",seg=8,rings=4,sz=0.55)
    # Fenster-Mirador zum Hafen + Tische + Tischkicker + Queimada-Kessel
    b.box(2.8,-3.75,1.05,4.6,0.5,0.09,"#8a6a48")
    for i in range(4): stool(b,1.1+i*1.15,-3.25,col="#6d3a2f")
    for cx,cy in [(-3.6,-1.2),(-0.8,-1.7),(1.8,-0.9),(-2.2,-3.4)]:
        table(b,cx,cy,round_=True)
        for a in (0.6,2.8,4.8): chair(b,cx+math.cos(a)*0.92,cy+math.sin(a)*0.85,rot=a+math.pi)
    b.box(4.3,2.7,0.85,1.5,1.05,0.22,"#2f5d3a")
    for i in range(4): b.cyl(3.75+i*0.37,2.7,1.0,0.025,1.15,"#c8ccd0",seg=5,axis='y')
    b.cyl(0.4,1.15,0.42,0.42,0.55,"#8a5c3a",seg=12)
    b.sphere(0.4,1.15,0.78,0.3,"#3a6ed8",seg=9,rings=4,sz=0.55)
    pendant(b,-2.5,-1.5,3.15); pendant(b,2.2,-1.8,3.15)
    people_in(b,[(-3.6,1.65,3.1,True),(-1.4,1.65,3.1,True),(-3.6,-2.15,0,True),(1.8,-1.85,0,True),
                 (2.2,-3.25,3.14,True),(-2.6,3.35,3.14,False)],pilgrim=True)
def build_canario(b,W,D,H):
    room(b,W,D,H,wall="#f2e6d0",floor="#9a8a76",accent="#b08a1f")
    counter(b,-1.4,2.45,6.8,col="#6d5638",top="#d8c8a8")
    shelf_bottles(b,-1.4,D/2-0.35,1.6,6.6,rows=3)
    b.box(2.9,2.85,1.45,1.25,0.6,0.55,"#3c4248")  # Kaffeemaschine
    b.box(2.9,2.52,1.28,1.0,0.06,0.3,"#c8ccd0")
    for i in range(12): b.cyl(-4.4+i*0.55,2.05,1.24,0.05,0.12,"#f2f0ea",seg=7)
    for i in range(5): stool(b,-4.2+i*1.35,1.6,col="#b08a1f")
    # Vitrine Bolleria/Tapas + TV + Spielautomat
    b.box(3.9,1.7,0.75,2.0,0.85,1.5,"#dfe8ec")
    for i in range(12):
        b.sphere(3.25+(i%4)*0.42,1.7,0.65+(i//4)*0.42,0.14,random.choice(["#e0aa5c","#c97a3a","#f0d8a8"]),seg=7,rings=3,sz=0.6)
    b.box(-4.9,D/2-0.14,2.7,1.9,0.08,1.1,"#14181f"); b.box(-4.9,D/2-0.18,2.7,1.75,0.04,0.95,"#3a7a4a")
    b.box(5.35,-2.9,0.85,0.75,0.65,1.7,"#7a1f2f"); b.box(5.35,-3.24,1.25,0.6,0.04,0.75,"#ffd98a")
    for cx,cy in [(-4.2,-0.8),(-1.4,-1.1),(1.5,-0.8),(-2.8,-3.2),(0.4,-3.3),(3.4,-2.6)]:
        table(b,cx,cy,s=0.95,col="#8a6a48")
        for a in (0,1.57,3.14,4.71): chair(b,cx+math.cos(a)*0.9,cy+math.sin(a)*0.72,rot=a+math.pi,col="#6d5638")
        b.cyl(cx,cy,0.83,0.05,0.16,"#e8e2d4",seg=6)
    # Kanarienvogel-Kaefig (Namensgeber, Rekonstruktion)
    b.cyl(-5.35,-3.5,2.15,0.34,0.85,"#c8ccd0",seg=10)
    b.sphere(-5.35,-3.5,2.1,0.13,"#f2d13a",seg=7,rings=4)
    pendant(b,-2.5,-1.8,3.1); pendant(b,2.0,-1.8,3.1)
    people_in(b,[(-3.5,1.6,3.1,True),(-0.8,1.6,3.1,True),(-4.2,-1.85,0,True),(1.5,0.25,3.1,True),
                 (0.4,-2.25,3.1,True),(-1.4,3.3,3.14,False)])
    dog(b,4.6,-3.7,2.2)
def build_mercado(b,W,D,H):
    room(b,W,D,H,wall="#eef0ea",floor="#a8b2b6",accent="#2f6d7a")
    # Zentraler Fisch-/Meeresfruechte-Bereich (Mercado marinero, ca. 240 m2)
    for row_y in (1.9,-0.4):
        b.box(0,row_y,0.55,9.6,1.5,1.1,"#dfe8ec")
        b.box(0,row_y,1.14,9.8,1.7,0.08,"#f4f8fa")
        for i in range(18):
            fx=-4.5+i*0.53
            b.sphere(fx,row_y+random.uniform(-0.45,0.45),1.28,0.19,random.choice(["#b8ccd4","#7a9ab0","#c23b2f","#d97a2b","#3a4a52"]),seg=7,rings=3,sz=0.45)
            b.cone(fx+0.24,row_y,1.18,0.13,0.1,"#e8f2f6",seg=6)
    # Obst/Gemuese-Bancadas Seiten
    for sx in (-6.2,6.2):
        b.box(sx,0.7,0.5,1.7,6.4,1.0,"#7a5c3e")
        for i in range(24):
            b.sphere(sx+random.uniform(-0.55,0.55),-2.1+i*0.24,1.12,0.16,random.choice(["#c23b2f","#e8a13a","#3f7a3a","#e8c53a","#7a4a8e"]),seg=6,rings=3)
    # Lavadero tradicional als Ruhepunkt + Kisten/Waagen
    b.box(0,-3.5,0.42,4.6,1.5,0.84,"#9a958c"); b.box(0,-3.5,0.88,4.2,1.15,0.08,"#7ab8d8")
    for i in range(8):
        b.box(-5.6+i*0.75,3.55,0.28,0.66,0.5,0.56,random.choice(["#2f6d7a","#c8ccd0","#3a6ed8"]))
        if i%3==0: b.box(-5.6+i*0.75,3.55,0.82,0.66,0.5,0.5,"#2f6d7a")
    for cx in (-3.5,0,3.5):
        b.box(cx,2.95,1.45,0.55,0.4,0.12,"#f2f0ea"); b.cyl(cx,2.95,0.75,0.05,1.3,"#3c4248",seg=6)
    for cx in (-4.5,-1.5,1.5,4.5): pendant(b,cx,0.7,3.7)
    people_in(b,[(-3,0.75,0,False),(1.5,0.75,3.1,False),(4,0.75,0,False),(-5.1,0.7,1.57,False),
                 (5.1,-0.6,-1.57,False),(0,3.0,3.14,False),(-2,-2.3,0.4,False)])
    cat(b,5.9,-3.6,1.1)
def build_lonja(b,W,D,H):
    room(b,W,D,H,wall="#cfe0e8",floor="#8fa4ae",accent="#2f5d7a")
    # Auktionshalle: Reihen Fischkisten, Subasta-Pult, Anzeige, Besuchergalerie/Pasarela
    for row in range(4):
        ry=2.6-row*1.55
        for i in range(11):
            cx=-6.5+i*1.3
            b.box(cx,ry,0.28,1.15,0.85,0.56,random.choice(["#2f6d9e","#3a8ab0","#c8ccd0"]))
            for j in range(4):
                b.sphere(cx-0.36+j*0.24,ry+random.uniform(-0.22,0.22),0.62,0.16,random.choice(["#b8ccd4","#7a9ab0","#c97a5c","#3a4a52"]),seg=6,rings=3,sz=0.45)
            b.box(cx,ry-0.5,0.72,0.5,0.04,0.3,"#f6f4ee")
    b.box(0,4.15,0.65,3.4,0.9,1.3,"#2f4a5c")  # Auktionator-Pult
    b.box(0,4.68,2.9,5.6,0.12,1.7,"#10161f"); b.box(0,4.6,2.9,5.3,0.05,1.45,"#1d4a6e")
    for i in range(8): b.box(-2.3+i*0.65,4.56,2.9,0.45,0.04,0.9,random.choice(["#ffd98a","#7ad8ff","#f2f0ea"]))
    # Galerie/Pasarela fuer Besucher (Glas)
    b.box(0,-4.35,3.05,W-1,1.5,0.18,"#6d7a82")
    b.box(0,-3.62,3.75,W-1,0.07,1.25,"#bfe0ee")
    for i in range(9): b.box(-6.4+i*1.6,-3.62,3.75,0.09,0.09,1.3,"#3c4a52")
    for i in range(7): person(b,-5.4+i*1.8,-4.35,0,scale=1.0)
    # Waagen, Hubwagen, Eis, Netze/Nasas
    for cx in (-6.8,6.8):
        b.box(cx,3.9,0.5,1.4,1.1,1.0,"#c8ccd0"); b.box(cx,3.9,1.35,0.8,0.5,0.5,"#f2f0ea")
        b.cone(cx,2.6,0.05,0.75,0.85,"#eaf4f8",seg=9)
    for i in range(5):
        b.cyl(-7.2,-2.8+i*1.15,0.55,0.48,1.1,"#6d5c48",seg=9)
        b.cyl(-7.2,-2.8+i*1.15,1.12,0.3,0.06,"#3a2c1c",seg=9)
    for cx in (-4.5,0,4.5): pendant(b,cx,0.4,4.4)
    people_in(b,[(-4,1.55,3.1,False),(-1,0.05,0.4,False),(2.5,1.55,3.1,False),(5,0.05,2.8,False),
                 (0,3.35,3.14,False),(-6,-1.6,1.2,False),(6,-1.6,-1.2,False)])
venue("WorldFamilyBar",'wfb',math.radians(-18),build_wfb,12,9,4.0)
venue("PubTitanic",'titanic',math.radians(24),build_titanic,12,9,4.2)
venue("EtelPan",'etel',math.radians(8),build_etel,5.6,7.4,4.6)
venue("OCentolo",'centolo',math.radians(-32),build_centolo,13,9,4.2)
venue("AGaleria",'galeria',math.radians(38),build_galeria,12,8.6,4.0)
venue("BarOCanario",'canario',math.radians(-12),build_canario,12,8.6,3.8)
venue("Mercado",'mercado',math.radians(16),build_mercado,15,9.6,4.6)
venue("Lonja",'lonja',math.radians(-42),build_lonja,16,10.4,5.6)
SIGNS=[("THE WORLD FAMILY",'wfb',"#c23b4e",1.15),("PUB TITANIC",'titanic',"#7ad8ff",0.95),
("etel&pan",'etel',"#5c7a4a",0.8),("O CENTOLO",'centolo',"#1f4a6e",0.95),
("A GALERIA",'galeria',"#6d3a2f",0.9),("BAR O CANARIO",'canario',"#b08a1f",0.9),
("MERCADO",'mercado',"#2f6d7a",1.0),("LONXA",'lonja',"#2f5d7a",1.1)]
for txt,key,col,size in SIGNS:
    c,ax,ay,rot,W,D,H=VENUES[{"wfb":"WorldFamilyBar","titanic":"PubTitanic","etel":"EtelPan","centolo":"OCentolo","galeria":"AGaleria","canario":"BarOCanario","mercado":"Mercado","lonja":"Lonja"}[key]]
    ca,sa=math.cos(rot),math.sin(rot)
    ox,oy=ax+(0*ca-(-D/2-0.35)*sa),ay+(0*sa+(-D/2-0.35)*ca)
    text_obj(txt,ox,oy,H-0.25,rot,size,col,c)
# vorhandene GLB-Assets: Camping, Bushaltestelle, Schild, Detailbaeume
def import_glb(fname,x_,y_,rot=0,scale=1):
    path=os.path.join(ASSETS,fname)
    if not os.path.exists(path): print("FEHLT",path); return
    before=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path)
    for o in bpy.data.objects:
        if o not in before and o.parent is None:
            o.location.x+=x_; o.location.y+=y_; o.rotation_euler.z+=rot; o.scale=(scale,scale,scale)
            for coll in list(o.users_collection): coll.objects.unlink(o)
            COL["06_Details"].objects.link(o)
import_glb("camping_set_world_family_lod1.glb",A['wfb'][0]+45,A['wfb'][1]+10,rot=math.radians(90))
import_glb("bus_stop_fisterra_lod1.glb",A['monbus'][0],A['monbus'][1])
import_glb("facade_sign_world_family_lod1.glb",A['wfb'][0]-8,A['wfb'][1]-8,scale=2)
for k in range(30):
    import_glb("tree_leaf_lod1.glb" if k%2 else "tree_pine_lod1.glb",random.uniform(-250,250),random.uniform(-100,650))
# Beschriftungen 3D-Karte
for lab in d['labels']:
    cu=bpy.data.curves.new(lab['t'],'FONT'); cu.body=lab['t']; cu.size=14; cu.align_x='CENTER'
    ob=bpy.data.objects.new("Label_"+lab['t'],cu); ob.location=(lab['p'][0],lab['p'][1],25)
    ob.rotation_euler=(math.radians(55),0,math.radians(35))
    COL["07_Beschriftungen"].objects.link(ob)
# Sonne + Kamera Vogelperspektive Ortskern/Hafen
bpy.ops.object.light_add(type='SUN',location=(500,-500,1000))
sun=bpy.context.object; sun.data.energy=4.5; sun.rotation_euler=(math.radians(45),0,math.radians(35))
for coll in list(sun.users_collection): coll.objects.unlink(sun)
scene.collection.objects.link(sun)
bpy.ops.object.camera_add(location=(950,-950,1050))
cam=bpy.context.object; cam.data.clip_start=1; cam.data.clip_end=20000; cam.data.lens=28
cam.rotation_euler=(Vector((0,250,0))-Vector(cam.location)).to_track_quat('-Z','Y').to_euler()
for coll in list(cam.users_collection): coll.objects.unlink(cam)
scene.collection.objects.link(cam); scene.camera=cam
for area in bpy.context.screen.areas:
    if area.type=='VIEW_3D':
        sp=area.spaces[0]; sp.clip_start=1; sp.clip_end=20000
        sp.shading.type='MATERIAL'; sp.region_3d.view_perspective='CAMERA'
# Info-Textblock mit Quellen/Ehrlichkeit
txt=bpy.data.texts.new("LIESMICH_Quellen_Annäherung")
txt.write("Fisterra Blender Detail v2\nBasis: 3D-Karte Fisterra (Kataster INSPIRE, OSM ODbL, PNOA-Orthofoto IGN/CNIG CC BY 4.0).\n"
"Google-Satelliten-/Street-View-Bilder wurden aus Lizenzgruenden NICHT kopiert/eingebettet, nur als Referenz betrachtet.\n"
"Dachmosaik: 24.659 Zellen aus PNOA-Luftbild gesampelt. Fassadenfarben/Fenster/Balkone: prozedurale Annahme.\n"
"Gebaeudehoehen geschaetzt (Geschosse x 3 m), Gelaende flach, Baumhoehen aus Kronengroesse geschaetzt.\n"
"Innenraeume (World Family Bar, Pub Titanic, Etel&Pan, O Centolo, A Galeria, Bar O Canario, Mercado, Lonja):\n"
"Rekonstruktion nach oeffentlichen Beschreibungen/Webrecherche, KEINE vermessenen Plaene, keine 1:1-Garantie.\n"
"Fahrzeuge/Personen/Tiere: prozedurale Figuren an plausiblen Orten; Wohnmobile/Boote an erfassten Positionen.\n")
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("FERTIG",OUT,"Objekte",len(bpy.data.objects),"Szenen",[s.name for s in bpy.data.scenes])
# GLB-Export neuer Asset-Gruppen fuers Spiel (lokale Koordinaten um Anker)
EXPORTS=[("Fahrzeuge_Autos_Wohnmobile_Bus","fahrzeuge"),("Boote_Hafen_30","boote"),
("Personen_Pilger_Einheimische_Fischer","personen"),("Tiere_Katzen_Hunde_Moewen","tiere"),
("Fassaden_Fenster_Tueren_Balkone","fassaden_details"),("Dachmosaik_PNOA_24659Zellen","dachmosaik"),
("Strassenmarkierungen_Zebrastreifen","markierungen"),("Strassenlaternen_Poller","laternen")]
os.makedirs(os.path.join(BASE,"export"),exist_ok=True)
for objname,slug in EXPORTS:
    ob=bpy.data.objects.get(objname)
    if not ob: continue
    bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True)
    bpy.context.view_layer.objects.active=ob
    bpy.ops.export_scene.gltf(filepath=os.path.join(BASE,"export",slug+".glb"),export_format='GLB',use_selection=True)
    print("EXPORT",slug)
for name,(col,ax,ay,rot,W,D,H) in VENUES.items():
    bpy.ops.object.select_all(action='DESELECT')
    for ob in col.objects: ob.select_set(True)
    if col.objects: bpy.context.view_layer.objects.active=list(col.objects)[0]
    bpy.ops.export_scene.gltf(filepath=os.path.join(BASE,"export","innenraum_"+name.lower()+".glb"),export_format='GLB',use_selection=True)
    print("EXPORT innenraum",name)
# Vorschau-Renderings
scene.render.resolution_x=1280; scene.render.resolution_y=800
scene.render.filepath=os.path.join(BASE,"vorschau_ortskern.png")
bpy.ops.render.render(write_still=True)
wfb_scene=bpy.data.scenes["Innen_WorldFamilyBar"]
bpy.context.window.scene=wfb_scene
wfb_scene.render.engine=scene.render.engine
wfb_scene.render.resolution_x=1280; wfb_scene.render.resolution_y=800
wfb_scene.render.filepath=os.path.join(BASE,"vorschau_world_family_bar.png")
bpy.ops.render.render(write_still=True)
bpy.context.window.scene=scene
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("RENDER FERTIG")
