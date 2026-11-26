from __future__ import annotations
import argparse
from neo4j import GraphDatabase
from neo4j.exceptions import AuthError, ServiceUnavailable
from config import settings
def main()->None:
 p=argparse.ArgumentParser(); p.parse_args(); s=settings(); d=GraphDatabase.driver(s['uri'],auth=(s['user'],s['password']))
 try:
  try:
   d.verify_connectivity(); print('Neo4j connectivity: PASS')
  except AuthError as e:
   raise SystemExit('Neo4j authentication failed. Check NEO4J_USER and NEO4J_PASSWORD in knowledge_graph/.env; use the password set when the DBMS was created.') from e
  except ServiceUnavailable as e:
   raise SystemExit('Neo4j is unavailable. Start the Neo4j Desktop DBMS and verify NEO4J_URI in knowledge_graph/.env.') from e
  with d.session(database=s['database']) as x:
   if s['wipe']:
    if input('Type WIPE to delete this graph: ')!='WIPE': raise SystemExit('Wipe cancelled')
    x.run('MATCH (n) CALL { WITH n DETACH DELETE n } IN TRANSACTIONS').consume()
   for label in ['CI','Location','User','Group','Company','Department','CostCenter','ProductModel','SoftwareModel','Task','Asset','Contract','SoftwareInstall']:
    x.run(f'CREATE CONSTRAINT {label.lower()}_sys_id IF NOT EXISTS FOR (n:{label}) REQUIRE n.sys_id IS UNIQUE').consume()
   for q in ['CREATE INDEX ci_name IF NOT EXISTS FOR (n:CI) ON (n.name)','CREATE INDEX ci_class IF NOT EXISTS FOR (n:CI) ON (n.sys_class_name)','CREATE INDEX ci_status IF NOT EXISTS FOR (n:CI) ON (n.operational_status)','CREATE INDEX service_criticality IF NOT EXISTS FOR (n:Service) ON (n.business_criticality)','CREATE INDEX task_number IF NOT EXISTS FOR (n:Task) ON (n.number)','CREATE FULLTEXT INDEX ci_search IF NOT EXISTS FOR (n:CI) ON EACH [n.name,n.fqdn,n.ip_address,n.serial_number]']: x.run(q).consume()
 finally: d.close()
if __name__=='__main__': main()
