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
