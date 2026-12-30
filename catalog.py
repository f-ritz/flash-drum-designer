from pathlib import Path
import sqlite3
from contextlib import closing

DB=Path(__file__).resolve().with_name('compounds.sqlite')

def key(s):
    return ' '.join(s.replace('_',' ').casefold().split())

def search(query,limit=60):
    q=key(query)
    if not q:return []
    with closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row
        rows=db.execute("""
        WITH matches AS (
          SELECT id,min(CASE WHEN term=? THEN rank ELSE 4+rank END) AS score
          FROM aliases WHERE term>=? AND term<? GROUP BY id
        )
        SELECT name,cas,formula,mw,flags FROM matches JOIN compounds USING(id) LEFT JOIN props USING(cas)
        ORDER BY score,length(name),name,cas LIMIT ?
        """,(q,q,q+chr(0x10ffff),limit))
        return [dict(r) for r in rows]

def properties(cas):
    import json
    with closing(sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)) as db:
        row=db.execute('SELECT data FROM props WHERE cas=?',(cas,)).fetchone()
        return json.loads(row[0]) if row else {}

def feed_row(r):
    p=properties(r['cas'])
    return ['_'.join(r['name'].split()),1,r['mw'],*[p.get(k,'') for k in ('A','B','C','Cpl')],
            p.get('Hvap298',p.get('HvapTb','')),p.get('Tc',''),p.get('Pc',''),p.get('omega',''),
            '','',p.get('Tmin',''),p.get('Tmax',''),r['cas']]

def estimates(p,t):
    """Optional corresponding-states estimates at a chosen reference T."""
    import math
    if not all(k in p for k in ['Tc','Pc','omega']):
        raise ValueError('Critical data and acentric factor required')
    tr=t/p['Tc']
    if not .5<=tr<=.9 or t<p.get('Tm',0):
        raise ValueError('Use a liquid reference temperature from 0.5 to 0.9 Tc, above melting.')
    w=p['omega']
    R=8.314462618
    data={}
    if 'Hvap298' not in p and 'HvapTb' not in p:
        data['ΔHvap']=R*p['Tc']*(7.08*(1-tr)**.354+10.95*w*(1-tr)**.456)
    if 'Cpl' not in p:
        cp=p.get('Cpg')
        if 'Joback' in p:
            a,b,c,d=p['Joback']
            cp=a+t*(b+t*(c+t*d))
        if cp and cp>0:
            data['Cp']=cp+R*(1.45+.45/(1-tr)+.25*w*(17.11+25.2*(1-tr)**(1/3)/tr+1.742/(1-tr)))
    return {k:v for k,v in data.items() if math.isfinite(v) and v>0}
