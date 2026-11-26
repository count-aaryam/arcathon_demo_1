from __future__ import annotations
import argparse, sqlite3
def main():
 p=argparse.ArgumentParser(); p.add_argument('--db',default='cmdb.db'); a=p.parse_args(); c=sqlite3.connect(a.db); c.execute('PRAGMA foreign_keys=ON'); ok=True
 def check(label,n):
  nonlocal ok; good=n==0; ok &= good; print(('PASS' if good else 'FAIL'),label, n if n else '')
 check('foreign_key_check',len(c.execute('PRAGMA foreign_key_check').fetchall()))
 check('unknown classes',c.execute('SELECT count(*) FROM cmdb_ci x LEFT JOIN sys_db_object o ON o.name=x.sys_class_name WHERE o.name IS NULL').fetchone()[0])
 check('self loops',c.execute('SELECT count(*) FROM cmdb_rel_ci WHERE parent=child').fetchone()[0])
 check('duplicate relationships',c.execute('SELECT count(*) FROM (SELECT parent,child,type,count(*) n FROM cmdb_rel_ci GROUP BY parent,child,type HAVING n>1)').fetchone()[0])
 for row in c.execute('SELECT sys_class_name,count(*) FROM cmdb_ci GROUP BY sys_class_name'): print('CLASS',*row)
 for row in c.execute('SELECT t.name,count(r.sys_id) FROM cmdb_rel_type t LEFT JOIN cmdb_rel_ci r ON r.type=t.sys_id GROUP BY t.name ORDER BY t.name'): print('REL',*row)
 classes={x:y for x,y in c.execute('SELECT name,super_class FROM sys_db_object')}
 missing=0
 for sid,leaf in c.execute('SELECT sys_id,sys_class_name FROM cmdb_ci'):
  cur=classes.get(leaf); chain=[]
  while cur: chain.append(cur); cur=classes.get(cur)
  for t in chain[1:]: missing += c.execute(f'SELECT count(*) FROM {t} WHERE sys_id=?',(sid,)).fetchone()[0]==0
 check('ancestor rows',missing)
 for label,sql,expected in [('missing support groups','SELECT count(*) FROM cmdb_ci WHERE operational_status=1 AND support_group IS NULL',2),('live service depends on non-operational','SELECT count(*) FROM cmdb_rel_ci r JOIN cmdb_ci ch ON ch.sys_id=r.child JOIN svc_ci_assoc a ON a.ci_id=r.parent WHERE ch.operational_status IN (2,6)',1),('orphan SaaS','SELECT count(*) FROM cmdb_ci c WHERE c.name="orphan-saas" AND NOT EXISTS(SELECT 1 FROM cmdb_rel_ci r WHERE r.parent=c.sys_id OR r.child=c.sys_id) AND NOT EXISTS(SELECT 1 FROM svc_ci_assoc a WHERE a.ci_id=c.sys_id)',1)]:
  n=c.execute(sql).fetchone()[0]; check(label,0 if n>=expected else 1)
 for row in c.execute('SELECT name,count(*) FROM (SELECT c.name FROM cmdb_ci_service_business b JOIN cmdb_ci c ON c.sys_id=b.sys_id JOIN cmdb_rel_ci r0 ON r0.parent=b.sys_id) GROUP BY name'): pass
 print('TABLE COUNTS');
 for row in c.execute("SELECT name,(SELECT count(*) FROM sqlite_master x WHERE x.name=name) FROM sqlite_master WHERE type='table' ORDER BY name"): print(row[0],c.execute(f'SELECT count(*) FROM "{row[0]}"').fetchone()[0])
 print('RESULT', 'PASS' if ok else 'FAIL'); c.close(); raise SystemExit(0 if ok else 1)
if __name__=='__main__': main()
