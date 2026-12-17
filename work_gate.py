"""Cross-product work admission. Cooperative gate; not an OS write lock."""
import argparse,json,sqlite3,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PLAN=ROOT/'coordination.json'
def load():return json.loads(PLAN.read_text(encoding='utf8'))
def db(path):
    c=sqlite3.connect(path,timeout=10)
    c.execute('create table if not exists claims(capability text primary key, owner text not null, worker text not null, claimed_at real not null)')
    return c
def claim(c,plan,cap,owner,worker):
    task=plan['capabilities'].get(cap)
    if not task:raise ValueError('unknown capability: register first')
    if task['owner']!=owner:raise ValueError('wrong owner; route to '+task['owner'])
    pending=[d for d in task['depends'] if plan['capabilities'][d]['state'] not in ('shadow_verified','accepted')]
    if pending:raise ValueError('dependencies pending: '+','.join(pending))
    if not worker.strip():raise ValueError('worker required')
    c.execute('begin immediate')
    try:
        row=c.execute('select owner,worker from claims where capability=?',(cap,)).fetchone()
        if row and tuple(row)!=(owner,worker):raise ValueError('active claim: '+row[1])
        if not row:c.execute('insert into claims values(?,?,?,?)',(cap,owner,worker,time.time()))
        c.commit()
        return {'ok':True,'capability':cap,'worker':worker,'reused':bool(row)}
    except Exception:c.rollback();raise
def release(c,cap,owner,worker):
    with c:
        n=c.execute('delete from claims where capability=? and owner=? and worker=?',(cap,owner,worker)).rowcount
    if not n:raise ValueError('claim owner mismatch or no claim')
    return {'ok':True}
def audit(plan):
    errors=[]
    caps=plan['capabilities']
    for k,v in caps.items():
        for d in v['depends']:
            if d not in caps:errors.append(k+': unknown dependency '+d)
    def visit(k,active):
        if k in active:errors.append('dependency cycle: '+k);return
        for d in caps[k]['depends']:
            if d in caps:visit(d,active|{k})
    for k in caps:visit(k,set())
    return {'ok':not errors,'errors':sorted(set(errors)),'capabilities':len(caps),'blocked':[k for k,v in caps.items() if any(caps.get(d,{}).get('state') not in ('shadow_verified','accepted') for d in v['depends'])]}
def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['claim','release','audit','list']);p.add_argument('--capability');p.add_argument('--owner');p.add_argument('--worker');a=p.parse_args()
    plan=load()
    with db(ROOT/'work_claims.sqlite3') as c:
        if a.action=='claim':r=claim(c,plan,a.capability,a.owner,a.worker)
        elif a.action=='release':r=release(c,a.capability,a.owner,a.worker)
        elif a.action=='audit':r=audit(plan);r['active_claims']=[list(x) for x in c.execute('select * from claims')]
        else:r=plan
    print(json.dumps(r,ensure_ascii=True))
if __name__=='__main__':main()
