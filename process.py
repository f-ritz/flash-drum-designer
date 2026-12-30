"""Screening equilibrium and hydraulic calculations. Flows in kmol/h."""
import math
import numpy as np
from scipy.optimize import brentq, least_squares
from equilibrium import Fluid, check, norm
from flash_drum_designer.sizing import *


def split(z,k):
    k=np.asarray(k,float)
    check(np.isfinite(k).all() and min(k)>0 and not np.allclose(k,1),'Check equilibrium ratios')
    def f(b): return sum(z*(k-1)/(1+b*(k-1)))
    b=0 if f(0)<=0 else 1 if f(1)>=0 else brentq(f,0,1)
    x=norm(z/(1+b*(k-1)))
    return b,x,norm(k*x)


def three(z,k,d):
    # K = y/x1, D = x2/x1. Strictly interior three-phase solutions only.
    a=np.array([k-1,d-1])
    check(np.all(a>-1) and np.linalg.matrix_rank(a)==2,'Independent positive partition ratios required')
    def fractions(u):
        weights=np.exp(np.r_[0,u])
        return weights/sum(weights)
    def residual(u):
        return a@(z/(1+fractions(u)[1:]@a))
    root=least_squares(residual,[0.,0.],bounds=(-20,20),gtol=1e-14)
    l,v,h=fractions(root.x)
    check(min(l,v,h)>1e-7 and max(abs(root.fun))<1e-9,'No resolved interior three-phase split')
    x=z/(l+v*k+h*d)
    return v,x,k*x,h,d*x


def fluid(rows,model,P,params):
    names=[r[0] for r in rows]
    props='\n'.join(' '.join([r[0],*map(str,r[3:11])]) for r in rows)
    w=Fluid(dict(Model=model,Pressure=P,Properties=props,Interactions=params),names)
    w.bounds=[r[13:15] for r in rows if len(r)>=15 and r[13]>0]
    return w


def solve(rows,model,params,T,P,mode,target,tin,quality):
    check(min(P,T,tin)>0 and 0<=quality<=1,'Use positive absolute conditions and feed vapor fraction 0–1')
    f=np.array([r[1] for r in rows],float)
    z=norm(f)
    if model=='Fixed K':
        check(mode=='TP','Fixed ratios support TP only')
        return T,*split(z,[r[11] for r in rows]),None
    w=fluid(rows,model,P,params)
    check(mode in ("TP","Adiabatic","Duty","Bubble","Dew","V/F"),"Unsupported flash mode")
    energy=min(w.cp)>0 and min(w.hv)>0
    check(energy or mode not in ('Adiabatic','Duty'),'Energy solve requires Cp and latent heat for every component')
    def state(t):
        if not w.cubic:
            check(min(t-273.15+w.C)>0 and t<min(w.data[:,5]),'Check Antoine range and critical temperature')
        v,x,y=w.flash(t,z)
        q=(w.H(t,z,False)+v*(y@w.hv)-w.H(tin,z,False)-quality*(z@w.hv))*sum(f)/3600
        return t,v,x,y,q if energy else None
    if mode=='TP':return state(T)
    if mode in ('Bubble','Dew'):
        t=w.point(z,mode=='Dew')
        return state(t)
    if mode=='V/F':check(0<target<1,'Target must lie between 0 and 1')
    def error(t):
        s=state(t)
        return s[1]-target if mode=='V/F' else s[-1]-(0 if mode=='Adiabatic' else target)
    last=None
    for t in np.linspace(max(100,T-250),T+250,201):
        try:e=error(t)
        except (ValueError,FloatingPointError):last=None;continue
        if e==0:return state(t)
        if last and e*last[1]<0:
            root=brentq(error,last[0],t)
            check(abs(error(root))<1e-6,'Unresolved energy or vapor target')
            return state(root)
        last=t,e
    raise ValueError('No temperature bracket within ±250 K of estimate')


def capacity(i,D,L,drop,visc):
    check(min(D,L,drop,visc)>0,'Positive vessel and droplet inputs required')
    vertical=i.orientation is DrumOrientation.VERTICAL
    area=math.pi*D**2/4
    liquid=i.level if vertical else area_fraction(i.level)
    vapor=area*(1 if vertical else 1-liquid)
    velocity=i.vapor_mass_flow_kg_s/i.vapor_density_kg_m3/vapor
    seconds=area*L*liquid*i.liquid_density_kg_m3/i.liquid_mass_flow_kg_s
    vmax=size_flash_drum(i).max_vapor_velocity_m_s
    delta=i.liquid_density_kg_m3-i.vapor_density_kg_m3
    vt=9.80665*delta*(drop*1e-6)**2/(18*visc)
    re=i.vapor_density_kg_m3*vt*drop*1e-6/visc
    required=velocity if vertical else velocity*(1-i.level)*D/L
    return (f'Vessel {D:.4g} × {L:.4g} m   Vapor capacity used incl. margin {velocity*i.margin/vmax:.2%}\n'
            f'Liquid time {seconds:.3f} s   Required {60*i.residence_time_min+i.surge_seconds:.3f} s\n'
            + (f'Vertical clearance {(1-i.level)*L:.4g} m   Required {i.vertical_vapor_disengagement_ratio*D:.4g} m\n' if vertical else '')
            + (f'Stokes settling {vt:.5g} m/s   Required {required:.5g} m/s' if re<1 else 'Stokes check unavailable, Reynolds number ≥ 1'))


def train(rows,model,params,tin,quality,steps,recycle):
    check(0<=recycle<1 and steps and model!='Fixed K','Provide a train, temperature-dependent model and recycle below one')
    fresh=np.array([r[1] for r in rows],float)
    back=fresh*0
    hback=0
    cp=np.array([r[6] for r in rows])
    hv=np.array([r[7] for r in rows])
    check(min(cp)>0 and min(hv)>0,"Train requires Cp and latent heat for all components")
    hfeed=fresh@(cp*(tin-298.15)+quality*hv)
    for iteration in range(200):
        flow=fresh+back
        h=hfeed+hback
        out=fresh*0
        log=[]
        pressure=None
        for kind,T,P in steps:
            check(kind in ('Flash','Heater','Cooler','Valve') and P>0 and T>0,'Check unit specifications')
            if kind=='Valve':check(pressure is not None and P<pressure,'Valve requires an upstream unit and lower pressure')
            pressure=P
            feed=[[r[0],a,*r[2:]] for r,a in zip(rows,flow)]
            t,b,x,y,q=solve(feed,model,params,T,P,'Adiabatic' if kind=='Valve' else 'TP',0,298.15+h/(flow@cp),0)
            gas=sum(flow)*b*y
            duty=0 if kind=='Valve' else q
            check(not(kind=='Heater' and q< -1e-6 or kind=='Cooler' and q>1e-6),'Duty sign conflicts with unit type')
            h+=duty*3600
            log.append(f'{kind}   {t:.3f} K   {P:g} bar   V/F {b:.6f}   Q {duty:.4g} kW')
            if kind=='Flash':
                out+=gas
                h-=gas@(cp*(t-298.15)+hv)
                flow=sum(flow)*(1-b)*x
                check(sum(flow)>0,'No liquid left to continue train')
                log.append(f'Vapor product {sum(gas):.6g} kmol/h   Forward liquid {sum(flow):.6g} kmol/h')
        diff=max(abs(flow*recycle-back))
        if diff<1e-9*sum(fresh) and abs(h*recycle-hback)<1e-7*max(abs(h),1):
            check(max(abs(fresh-out-flow*(1-recycle)))<1e-7*sum(fresh),'Train balance failed')
            return '\n'.join(log+[f'Product {sum(flow)*(1-recycle):.6g} kmol/h   Return {sum(flow)*recycle:.6g} kmol/h   Iterations {iteration+1}'])
        back,hback=flow*recycle,h*recycle
    raise ValueError('Recycle failed to close')
