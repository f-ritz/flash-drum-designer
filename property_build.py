"""Compile a read-only property index. Preserve absent data as SQL NULL."""
import csv, math, json
from collections import defaultdict,Counter

def enrich(db,root):
    import chemicals as c
    tables=defaultdict(dict)
    def records(folder,filename):
        with (root/folder/(filename+'.tsv')).open(encoding='utf8') as fp:
            yield from csv.DictReader(fp,delimiter='\t')
    def number(x):
        try:
            f=float(x)
            if math.isfinite(f):return f
        except (ValueError,TypeError):pass
    for source,base in [('Landolt_antoine_V20',math.log(10)),('Antoine Collection Poling',1)]:
        for r in records('Vapor Pressure',source):
            a,b,d,lo,hi=[number(r[k]) for k in ('A','B','C','Tmin','Tmax')]
            if None in (a,b,d,lo,hi) or lo>=hi or lo+d<=0 or b<=0:continue
            tables[r['CAS']].update(A=a/base-math.log10(133.322368),B=b/base,C=d+273.15,Tmin=lo,Tmax=hi,fit=source)
    for folder,file,keys in [
        ('Heat Capacity','CRC Standard Thermodynamic Properties of Chemical Substances','Cpg Cpl Cps Gfg Gfl Gfs S0l S0s'),
        ('Heat Capacity','PolingDatabank','Cpg Cpl'),
        ('Phase Change','Ghazerati Appendix Vaporization Enthalpy','Hvap298'),
        ('Phase Change','CRC Handbook Heat of Vaporization','Hvap298 HvapTb')]:
        for r in records(folder,file):
            for k in keys.split():
                v=number(r[k])
                if v is not None:
                    tables[r['CAS']][k]=v
                    tables[r['CAS']][k+' source']=file
    for r in records('Density','VDI PPDS Density of Saturated Liquids'):
        vals=[number(r[k]) for k in ['Tc','rhoc','A','B','C','D']]
        if None not in vals:tables[r['CAS']]['VDI']=vals
    for r in records('Misc','joback_predictions'):
        raw=r['CAS']
        cas=raw[:-3]+'-'+raw[-3:-1]+'-'+raw[-1] if raw.isdigit() else raw
        poly=[number(r['Cpg'+str(i)]) for i in range(4)]
        if None not in poly:tables[cas]['Joback']=poly
        val=number(r['Hvap'])
        if val and val>0:tables[cas]['Joback HvapTb estimate']=val
    for r in records('Heat Capacity','Zabransky'):
        cas=r['CASRN']
        t=298.15
        if 'Cpl' in tables[cas] or not (number(r['Tmin']) or 1e8)<=t<=(number(r['Tmax']) or 0):continue
        poly=[number(r['A'+str(i)+'-spline']) for i in range(1,5)]
        if None not in poly and any(poly):
            cp=8.314462618*sum(a*(t/100)**i for i,a in enumerate(poly))
            if cp>0:tables[cas].update(Cpl=cp,**{'Cpl source':'Zabransky spline at 298.15 K'})
    db.execute("CREATE TABLE props(cas TEXT PRIMARY KEY, data TEXT, flags TEXT)")
    counts=Counter()
    for (cas,) in db.execute('SELECT cas FROM compounds'):
        p=tables.get(cas,{})
        for k in 'Tc Pc Vc omega Tb Tm Tt Pt Hfus Hfg Hfl Hfs S0g'.split():
            try:v=number(getattr(c,k)(cas))
            except (ValueError,KeyError,OverflowError):continue
            if v is not None:p[k]=v
        if not p:continue
        if 'Pc' in p:p['Pc']/=1e5
        if 'Hvap298' not in p and 'Hfg' in p and 'Hfl' in p and p['Hfg']>p['Hfl']:
            p['Hvap298']=p['Hfg']-p['Hfl']
            p['Hvap298 source']='Hfg minus Hfl, 298 K'
        flags=[]
        if 'A' in p:flags.append('Antoine')
        if all(k in p for k in ['Tc','Pc','omega']):flags.append('EOS')
        if p.get('Cpl',0)>0 and (p.get('Hvap298',0)>0 or p.get('HvapTb',0)>0):flags.append('Heat')
        if 'Joback' in p:flags.append('Joback')
        if 'EOS' in flags and ('Joback' in p or 'Cpl' in p or 'Cpg' in p):counts['EOS + Cp input']+=1
        counts.update(flags)
        counts['all three']+=all(f in flags for f in ['Antoine','Heat','EOS'])
        counts['any']+=1
        db.execute('INSERT INTO props VALUES (?,?,?)',(cas,json.dumps(p,allow_nan=False),' '.join(flags)))
    print('Property coverage',dict(counts))
    assert counts['EOS']>1000 and counts['Antoine']>500
