import math, random
N=8; FPS=30; R=10.0; RB=1.0; BR=1.5; G=16.0; SUB=6; MAXF=885
def simulate(seed, vb=9.0, gap0=1e9, gdec=0, gmin=1e9, jump_p=.35, pd0=.55, minwin=0.0, r1=5.0, t1=22.0, agm=1.0, push=11.0, shove_p=.5):
    rg=random.Random(seed); dt=1.0/(FPS*SUB)
    P=[];V=[]
    for i in range(N):
        a=2*math.pi*i/N+rg.uniform(-.2,.2); r=rg.uniform(5.6,7.4); P.append([r*math.cos(a),r*math.sin(a)]); V.append([0.0,0.0])
    Z=[0.0]*N; VZ=[0.0]*N; out=[False]*N
    wb=[.6+1.2*rg.random() for _ in range(N)]; ag=[.4+.35*rg.random() for _ in range(N)]
    st=['idle']*N; stt=[0.0]*N; tgt=[None]*N; dn=[rg.uniform(.6,1.6) for _ in range(N)]
    wt=[[0.0,0.0] for _ in range(N)]; wn=[0.0]*N
    dec={}; boulders=[]; bid=0; nextsp=0.0
    def strike(f,t,att,vic,ux,uy,k):
        if t<inv[vic] or out[vic] or out[att]: return
        inv[vic]=t+.45; shove=rg.random()<shove_p; ko=False
        alive_n=sum(1 for q in range(N) if not out[q])
        if not shove: hp[vic]-=1
        if (not shove) and hp[vic]<=0 and alive_n>1:
            out[vic]=True; V[vic]=[ux*19+rg.uniform(-2,2),uy*19+rg.uniform(-2,2)]; VZ[vic]=rg.uniform(7,10); exits.append((f,vic)); hits.append((f,vic,P[vic][0],P[vic][1],att)); ko=True
        elif shove:
            V[vic][0]+=ux*15.5; V[vic][1]+=uy*15.5; VZ[vic]=4.8; Z[vic]=max(Z[vic],0.02); hot[vic]=t+.7
        else:
            V[vic][0]+=ux*11; V[vic][1]+=uy*11; VZ[vic]=3.6; Z[vic]=max(Z[vic],0.02); hot[vic]=t+.6
        V[att][0]-=ux*3.5; V[att][1]-=uy*3.5; st[att]='cool'; stt[att]=t+.55
        lastatk[vic]=(f,att); strikes.append((f,att,vic,P[vic][0],P[vic][1],hp[vic],ko)); bumps.append((f,P[vic][0],P[vic][1],12.0 if (ko or shove) else 8.0)); acts.append((f,att,vic,'ko' if ko else ('shove' if shove else 'hit')))
    hist=[]; bhist=[]; hits=[]; exits=[]; jumps=[]; bumps=[]; spawns=[]; lunges=[]; scared_h=[]; crumbles=[]
    lastatk={}; acts=[]; stl=[]; hot=[0.0]*N; hp=[5]*N; inv=[0.0]*N; strikes=[]; win=None; wf=None; lastland=[-9.0]*N
    reffh=[]
    for f in range(1,MAXF+1):
        t=f/FPS
        Reff=R-(R-r1)*min(1.0,max(0.0,(t-3.0)/(t1-3.0))) if win is None else Reff
        reffh.append(Reff)
        alive=[i for i in range(N) if not out[i]]
        if win is None and t>=nextsp:
            tg=rg.choice(alive); pp=P[tg]
            th=rg.uniform(0,6.283)
            if boulders and rg.random()<.5: th=math.atan2(boulders[-1]['dy'],boulders[-1]['dx'])+rg.choice([1.57,-1.57,.8,-.8])
            dx,dy=math.cos(th),math.sin(th); px,py=-dy,dx; d=pp[0]*px+pp[1]*py+rg.gauss(0,.9); d=max(-R+1.5,min(R-1.5,d))
            boulders.append(dict(id=bid,dx=dx,dy=dy,px=px,py=py,d=d,t0=t,s=-(R+4),dead=None)); spawns.append((f,bid,th,d)); bid+=1
            nextsp=t+max(gmin,gap0-gdec*t)
        ACC=[(0.0,0.0)]*N; scared=[False]*N
        if win is None:
            for i in alive:
                x,y=P[i]; ax=ay=0.0; r=math.hypot(x,y); s=st[i]
                if t>=wn[i]:
                    rr=6.2*math.sqrt(rg.random()); aa=rg.uniform(0,6.283); wt[i]=[rr*math.cos(aa),rr*math.sin(aa)]; wn[i]=t+rg.uniform(1.2,2.6)
                if s=='windup':
                    j=tgt[i]
                    if j is None or out[j]: st[i]='idle'
                    elif t>=stt[i]: st[i]='lunge'; stt[i]=t+.38; lunges.append((f,i))
                    else: ax=-V[i][0]*5; ay=-V[i][1]*5
                elif s=='lunge':
                    j=tgt[i]
                    if j is None or out[j] or t>=stt[i]: st[i]='cool'; stt[i]=t+.5
                    else:
                        ux,uy=P[j][0]-x,P[j][1]-y; d=math.hypot(ux,uy)+1e-6; ax=ux/d*26; ay=uy/d*26
                elif s=='chase':
                    j=tgt[i]
                    if j is None or out[j] or t>=stt[i]: st[i]='idle'
                    else:
                        ux,uy=P[j][0]-x,P[j][1]-y; d=math.hypot(ux,uy)+1e-6
                        if d<3.2: st[i]='windup'; stt[i]=t+.35
                        else: ax=ux/d*17-V[i][0]*.8; ay=uy/d*17-V[i][1]*.8
                elif s=='cool':
                    ax=-V[i][0]*3; ay=-V[i][1]*3
                    if t>=stt[i]: st[i]='idle'
                else:
                    ax=(wt[i][0]-x)*1.6-V[i][0]*1.2; ay=(wt[i][1]-y)*1.6-V[i][1]*1.2
                    for j in alive:
                        if j!=i:
                            dx_,dy_=x-P[j][0],y-P[j][1]; d_=math.hypot(dx_,dy_)+1e-6
                            if d_<5.5: ax+=dx_/d_*(5.5-d_)*3.5; ay+=dy_/d_*(5.5-d_)*3.5
                    if t>=dn[i]:
                        dn[i]=t+rg.uniform(.5,1.3)
                        if rg.random()<ag[i]:
                            c=[(-math.hypot(P[j][0]-x,P[j][1]-y)+rg.uniform(0,2.5),j) for j in alive if j!=i and math.hypot(P[j][0]-x,P[j][1]-y)<14]
                            if c: c.sort(reverse=True); tgt[i]=c[0][1]; st[i]='chase'; stt[i]=t+1.8
                lim=Reff-1.8
                if r>lim: ax+=-x/r*(r-lim)*7; ay+=-y/r*(r-lim)*7
                if r>Reff-0.8 and st[i] in('windup','lunge'): st[i]='cool'; stt[i]=t+.4
                for b in boulders:
                    if b['dead'] is not None: continue
                    sb=b['s']; si=x*b['dx']+y*b['dy']; tta=(si-sb)/vb; ld=x*b['px']+y*b['py']-b['d']
                    if -0.6<tta<1.7 and abs(ld)<BR+RB+1.6: scared[i]=True
                    if 0<tta<1.5 and abs(ld)<BR+RB+.9:
                        key=(i,b['id'])
                        if key not in dec:
                            pd=min(.95,pd0+.3*wb[i]); r_=rg.random()
                            dec[key]=None if r_>pd else ('jump' if rg.random()<jump_p else 'side')
                        dd=dec[key]
                        if dd=='side':
                            sg=1 if ld>=0 else -1
                            want=(b['d']+sg*(BR+RB+1.4))-(ld+b['d']); ax+=b['px']*want*22; ay+=b['py']*want*22
                            if st[i] in('windup','lunge'): st[i]='cool'; stt[i]=t+.3
                        elif dd=='jump' and Z[i]<=0.001 and tta<.42:
                            VZ[i]=10.6; Z[i]=0.01; jumps.append((f,i)); dec[key]='done'
                ACC[i]=(ax,ay)
        else:
            # winner centres itself
            w=win[0]; x,y=P[w]; ACC[w]=(-x*4-V[w][0]*3,-y*4-V[w][1]*3)
        for _ in range(SUB):
            for b in boulders:
                if b['dead'] is None: b['s']+=vb*dt
            for i in range(N):
                x,y=P[i]
                if out[i]:
                    VZ[i]-=G*dt; Z[i]+=VZ[i]*dt; P[i][0]+=V[i][0]*dt; P[i][1]+=V[i][1]*dt; V[i][0]*=1-.2*dt; V[i][1]*=1-.2*dt
                    continue
                ax,ay=ACC[i]
                V[i][0]+=ax*dt; V[i][1]+=ay*dt
                air=Z[i]>0.001
                dmp=.9 if not air else 3.0
                V[i][0]*=1-dmp*dt; V[i][1]*=1-dmp*dt
                sp=math.hypot(*V[i]); cap=12.0 if st[i]=='lunge' else (15.0 if t<hot[i] else 8.0)
                if sp>cap: V[i][0]*=cap/sp; V[i][1]*=cap/sp
                P[i][0]+=V[i][0]*dt; P[i][1]+=V[i][1]*dt
                if air or VZ[i]>0:
                    VZ[i]-=G*dt; Z[i]+=VZ[i]*dt
                    if Z[i]<=0:
                        if VZ[i]<-5: lastland[i]=t
                        Z[i]=0.0; VZ[i]=0.0
                if win is None and math.hypot(*P[i])>Reff+.15 and Z[i]<=0.001:
                    if sum(1 for q in range(N) if not out[q])>1:
                        out[i]=True; VZ[i]=.5; exits.append((f,i))
                elif win is not None and math.hypot(*P[i])>R-1.2:
                    P[i][0]*=.995; P[i][1]*=.995
            al=[i for i in range(N) if not out[i]]
            for ai,a in enumerate(al):
                for b_ in al[ai+1:]:
                    dx_,dy_=P[b_][0]-P[a][0],P[b_][1]-P[a][1]; d=math.hypot(dx_,dy_)
                    if 0<d<2*RB and abs(Z[a]-Z[b_])<1.6:
                        nx,ny=dx_/d,dy_/d; k=(V[a][0]-V[b_][0])*nx+(V[a][1]-V[b_][1])*ny
                        if k>0:
                            e=.95; V[a][0]-=e*k*nx; V[a][1]-=e*k*ny; V[b_][0]+=e*k*nx; V[b_][1]+=e*k*ny
                            if st[a]=='lunge' and tgt[a]==b_: strike(f,t,a,b_,nx,ny,k)
                            elif st[b_]=='lunge' and tgt[b_]==a: strike(f,t,b_,a,-nx,-ny,k)
                            elif k>3: bumps.append((f,(P[a][0]+P[b_][0])/2,(P[a][1]+P[b_][1])/2,k))
                        o=(2*RB-d)/2; P[a][0]-=nx*o; P[a][1]-=ny*o; P[b_][0]+=nx*o; P[b_][1]+=ny*o
            if win is None:
                for b in boulders:
                    if b['dead'] is not None: continue
                    bx=b['px']*b['d']+b['dx']*b['s']; by=b['py']*b['d']+b['dy']*b['s']
                    for i in al:
                        if out[i]: continue
                        dd=math.sqrt((P[i][0]-bx)**2+(P[i][1]-by)**2+((Z[i]+RB)-BR)**2)
                        if dd<BR+RB*.9 and sum(1 for q in range(N) if not out[q])>1:
                            out[i]=True; hits.append((f,i,P[i][0],P[i][1],b['id'])); exits.append((f,i))
                            sg=rg.choice([-1,1])
                            V[i]=[b['dx']*vb*.95+b['px']*sg*rg.uniform(0,2.5),b['dy']*vb*.95+b['py']*sg*rg.uniform(0,2.5)]; VZ[i]=rg.uniform(6,9)
        # boulder bookkeeping
        for b in boulders:
            if b['dead'] is None and (b['s']>R+4.5): b['dead']='gone'
        alive=[i for i in range(N) if not out[i]]
        if win is None and len(alive)==1 and f>max([e[0] for e in exits] or [0])+3:
            win=(alive[0],f); wf=f
            for b in boulders:
                if b['dead'] is None: b['dead']='crumble'; crumbles.append((f,b['id'],b['px']*b['d']+b['dx']*b['s'],b['py']*b['d']+b['dy']*b['s']))
        scared=[(t<inv[i]+.5 or hp[i]<=1) for i in range(N)]
        sqz=[1.0]*N
        for i in range(N):
            if out[i]: continue
            if Z[i]>0.05: sqz[i]=1+min(.18,abs(VZ[i])*.016)
            elif t-lastland[i]<.13: sqz[i]=.78
            elif st[i]=='windup': sqz[i]=.84
            elif st[i]=='lunge': sqz[i]=.93
        stl.append(list(st)); hist.append(([ (P[i][0],P[i][1],Z[i]) for i in range(N)],list(out),sqz,list(scared),[(V[i][0],V[i][1]) for i in range(N)]))
        bhist.append([(b['id'],b['px']*b['d']+b['dx']*b['s'],b['py']*b['d']+b['dy']*b['s'],b['dead']) for b in boulders if b['dead'] in (None,)])
        if win is not None and f>=win[1]+95: break
        if win is None and f>=MAXF-40 and False: pass
    if win is None: return None
    kills={}
    for (f,i) in exits:
        la=lastatk.get(i)
        if la and f-la[0]<=80: kills[i]=la[1]
    return dict(acts=acts,stl=stl,kills=kills,strikes=strikes,lastatk=lastatk,reff=reffh,hist=hist,bhist=bhist,hits=hits,exits=exits,jumps=jumps,bumps=bumps,spawns=spawns,lunges=lunges,crumbles=crumbles,win=win,boulders=[dict(b) for b in boulders],vb=vb,last=len(hist),seed=seed)
if __name__=="__main__":
    import sys
    lo,hi=int(sys.argv[1]),int(sys.argv[2]); res=[]
    for s in range(lo,hi):
        r=simulate(s)
        if not r: continue
        ex=[f for f,i in r['exits']]; w=r['win'][1]/30
        if len(r['exits'])<7: continue
        gaps=[b-a for a,b in zip(ex,ex[1:])]
        sc=(ex[0]/30<12)+(min(gaps)>=6)+(max(gaps)<150)
        res.append((sc,-abs(w-27),s,round(w,1),round(ex[0]/30,1),len(r['hits']),len(r['jumps'])))
    res.sort(reverse=True); print(res[:8])
