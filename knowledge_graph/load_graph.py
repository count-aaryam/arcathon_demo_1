from __future__ import annotations
import argparse, sqlite3, time
import re
from neo4j import GraphDatabase
from config import settings
from mapping import ENTITY_LABELS,REL_TYPES,REFERENCE_EDGES,MAPPED_CI_TABLES
SERVICE_LABELS={'Service','BusinessService','ServiceOffering','ApplicationService'}
APPLICATION_LABELS={'Application','BusinessApplication','AppServer','WebServer','Tomcat'}
ORG_LABELS={'Company','Location','Department','CostCenter','User','Group','ProductModel','SoftwareModel'}
def resolve_choices(db, table, values):
 choices={(r['element'],r['value']):r['label'] for r in db.execute('SELECT element,value,label FROM sys_choice WHERE tbl IN (?,?)',(table,'cmdb_ci'))}
 for field in ('operational_status','install_status','environment','business_criticality'):
  if field in values and values[field] is not None:
   raw=str(values[field]); values[field+'_code']=raw; values[field]=choices.get((field,raw),raw)
 return values
def lineage_tables(db, class_name):
 parents={r['name']:r['super_class'] for r in db.execute('SELECT name,super_class FROM sys_db_object')}; chain=[]; cur=class_name
 while cur: chain.append(cur); cur=parents.get(cur)
 return list(reversed(chain))
def merged_ci_row(db, base):
 values={k:v for k,v in dict(base).items() if v is not None}; class_name=values.get('sys_class_name','cmdb_ci')
 for table in lineage_tables(db,class_name)[1:]:
  row=db.execute(f'SELECT * FROM "{table}" WHERE sys_id=?',(values['sys_id'],)).fetchone()
  if row: values.update({k:v for k,v in dict(row).items() if v is not None})
 return resolve_choices(db,'cmdb_ci',values)
def main()->None:
 p=argparse.ArgumentParser(); p.add_argument('--batch-size',type=int); p.add_argument('--only',choices=['nodes','edges']); p.add_argument('--dry-run',action='store_true'); a=p.parse_args(); s=settings(); batch=a.batch_size or s['batch_size']; t=time.time(); db=sqlite3.connect(f'file:{s["sqlite_path"]}?mode=ro',uri=True); db.row_factory=sqlite3.Row
 print('SQLite:',s['sqlite_path']); print('Tables:',db.execute("select count(*) from sqlite_master where type='table'").fetchone()[0]); print('Batch size:',batch)
 if a.dry_run: print('DRY RUN: would load metadata-derived CI nodes, entity nodes, references, CMDB relationships, and associations.'); return
 d=GraphDatabase.driver(s['uri'],auth=(s['user'],s['password']))
 try:
  d.verify_connectivity()
  with d.session(database=s['database']) as neo:
   if a.only!='edges':
    for table, label in ENTITY_LABELS.items():
     exists=db.execute("select 1 from sqlite_master where type='table' and name=?",(table,)).fetchone()
     if not exists: continue
     entity_rows=[]
     for record in db.execute(f'SELECT * FROM "{table}"'):
      values=resolve_choices(db,table,{k:v for k,v in dict(record).items() if v is not None})
      if values.get('sys_id'): entity_rows.append({'sys_id':values.pop('sys_id'),'props':values})
     if entity_rows:
      layer='OrganizationLayer' if label in ORG_LABELS else 'SupportLayer'
      neo.execute_write(lambda tx, rows=entity_rows, entity_label=label, layer=layer: tx.run(f'UNWIND $rows AS row MERGE (n:{entity_label} {{sys_id:row.sys_id}}) SET n += row.props, n:{layer}',rows=rows).consume())
     print(f'Loaded {label} nodes:',len(entity_rows))
    rows=[]
    for record in db.execute('select * from cmdb_ci'):
     values=merged_ci_row(db,record); rows.append({'sys_id':values.pop('sys_id'),'props':values,'sys_class_name':record['sys_class_name']})
    neo.execute_write(lambda tx: tx.run('UNWIND $rows AS row MERGE (n:CI {sys_id:row.sys_id}) SET n += row.props',rows=rows).consume())
    classes={r['name']:r['super_class'] for r in db.execute('select name,super_class from sys_db_object')}
    labels={r['name']:r['label'] for r in db.execute('select name,label from sys_db_object')}
    for cls in sorted({r['sys_class_name'] for r in rows}):
     lineage=[]; cur=cls
     while cur:
      label=labels.get(cur)
      if cur in MAPPED_CI_TABLES and label and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',label): lineage.append(label)
      cur=classes.get(cur)
     if lineage:
      label_text=':'.join(reversed(lineage))
      layer='BusinessLayer' if any(x in SERVICE_LABELS for x in lineage) else 'ApplicationLayer' if any(x in APPLICATION_LABELS for x in lineage) else 'InfrastructureLayer'
      neo.execute_write(lambda tx, text=label_text, leaf=cls, layer=layer: tx.run(f'MATCH (n:CI) WHERE n.sys_class_name=$leaf REMOVE n:BusinessLayer:ApplicationLayer:InfrastructureLayer:Tomcat:Rack:VMwareInstance SET n:{text}:{layer}',leaf=leaf).consume())
   if a.only != 'nodes':
    loaded_ids={r['sys_id'] for r in db.execute('select sys_id from cmdb_ci')}
    for table in ENTITY_LABELS:
     if db.execute("select 1 from sqlite_master where type='table' and name=?",(table,)).fetchone(): loaded_ids.update(r['sys_id'] for r in db.execute(f'SELECT sys_id FROM "{table}"'))
    rel_rows=list(db.execute('SELECT r.sys_id,r.parent,r.child,r.type,t.name FROM cmdb_rel_ci r JOIN cmdb_rel_type t ON t.sys_id=r.type'))
    for rel in rel_rows:
     rel_type=REL_TYPES.get(rel['name'], ''.join(ch if ch.isalnum() else '_' for ch in rel['name'].split('::',1)[0]).upper())
     cypher=f'MERGE (a:CI {{sys_id:$parent}}) SET a.stub=$parent_stub MERGE (b:CI {{sys_id:$child}}) SET b.stub=$child_stub MERGE (a)-[r:{rel_type} {{sys_id:$sys_id}}]->(b) SET r.snow_type=$snow_type, r.mapped=$mapped'
     neo.execute_write(lambda tx, row=rel, typ=rel_type: tx.run(cypher,parent=row['parent'],child=row['child'],sys_id=row['sys_id'],snow_type=row['name'],mapped=row['name'] in REL_TYPES,parent_stub=row['parent'] not in loaded_ids,child_stub=row['child'] not in loaded_ids).consume())
    for table, column, rel_type, target_label in REFERENCE_EDGES:
     if not db.execute("select 1 from sqlite_master where type='table' and name=?",(table,)).fetchone(): continue
     columns={r['name'] for r in db.execute(f'pragma table_info("{table}")')}
     if column not in columns: continue
     for record in db.execute(f'SELECT sys_id, "{column}" AS target FROM "{table}" WHERE "{column}" IS NOT NULL'):
      cypher=f'MERGE (a {{sys_id:$source}}) MERGE (b {{sys_id:$target}}) SET b:{target_label}, b.stub=$stub MERGE (a)-[r:{rel_type} {{via:$via}}]->(b)'
      neo.execute_write(lambda tx, row=record, typ=rel_type, is_stub=record['target'] not in loaded_ids: tx.run(cypher,source=row['sys_id'],target=row['target'],via=column,stub=is_stub).consume())
    for table, source_col, target_col, rel_type, source_label, target_label in [('sys_user_grmember','user','group','MEMBER_OF','User','Group'),('svc_ci_assoc','service_id','ci_id','INCLUDES_CI','Service','CI')]:
     if db.execute("select 1 from sqlite_master where type='table' and name=?",(table,)).fetchone():
      for record in db.execute(f'SELECT "{source_col}" AS source, "{target_col}" AS target FROM "{table}"'):
       neo.execute_write(lambda tx, row=record, typ=rel_type: tx.run(f'MERGE (a {{sys_id:$source}}) SET a:{source_label} MERGE (b {{sys_id:$target}}) SET b:{target_label} MERGE (a)-[r:{typ}]->(b)',source=row['source'],target=row['target']).consume())
   else:
    rel_rows=[]
  print('Loaded CI nodes:',len(rows) if a.only!='edges' else 0,'relationships:',len(rel_rows),'elapsed:',round(time.time()-t,2),'s')
 finally: d.close(); db.close()
 if a.only != 'nodes':
  from export_graph import export_graph
  export_graph()
if __name__=='__main__': main()
