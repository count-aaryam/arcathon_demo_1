from __future__ import annotations
import argparse, json
from pathlib import Path
from neo4j import GraphDatabase
from config import settings

ROOT = Path(__file__).resolve().parent

def export_graph(output: Path | None = None) -> Path:
    cfg=settings(); target=output or ROOT/'export'/'graph.json'; target.parent.mkdir(parents=True,exist_ok=True)
    driver=GraphDatabase.driver(cfg['uri'],auth=(cfg['user'],cfg['password']))
    try:
        driver.verify_connectivity()
        with driver.session(database=cfg['database']) as session:
            nodes=[dict(r) for r in session.run('MATCH (n) RETURN elementId(n) AS id, labels(n) AS labels, properties(n) AS properties')]
            edges=[dict(r) for r in session.run('MATCH (a)-[r]->(b) RETURN elementId(a) AS source, elementId(b) AS target, type(r) AS type, properties(r) AS properties')]
        target.write_text(json.dumps({'nodes':nodes,'relationships':edges},indent=2,default=str),encoding='utf8')
        print(f'Exported graph: {target} ({len(nodes)} nodes, {len(edges)} relationships)')
        return target
    finally:
        driver.close()

def main()->None:
    p=argparse.ArgumentParser(); p.add_argument('--output',type=Path); a=p.parse_args(); export_graph(a.output)
if __name__=='__main__': main()
