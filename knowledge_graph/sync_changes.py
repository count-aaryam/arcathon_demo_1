"""Incrementally synchronize SQLite changes into Neo4j."""
from __future__ import annotations
import argparse, json, logging, os, sqlite3, subprocess, sys, time
from pathlib import Path
from typing import Any
from neo4j import GraphDatabase
from neo4j.exceptions import AuthError, ServiceUnavailable
from config import settings
from load_graph import merged_ci_row, resolve_choices
from mapping import ENTITY_LABELS, MAPPED_CI_TABLES, REFERENCE_EDGES, REL_TYPES

LOG = logging.getLogger("cmdb-sync")
ROOT = Path(__file__).resolve().parent
JOIN_TABLES = {
    "sys_user_grmember": ("user", "group", "MEMBER_OF", "User", "Group"),
    "svc_ci_assoc": ("service_id", "ci_id", "INCLUDES_CI", "Service", "CI"),
}

def qi(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'

def columns(db: sqlite3.Connection, table: str) -> list[str]:
    return [r["name"] for r in db.execute(f"PRAGMA table_info({qi(table)})")]

def row_json(prefix: str, cols: list[str]) -> str:
    args = ", ".join(f"'{c}', {prefix}.{qi(c)}" for c in cols)
    return f"json_object({args})"

def pk_expr(prefix: str, pk: list[str]) -> str:
    if len(pk) == 1:
        return f"CAST({prefix}.{qi(pk[0])} AS TEXT)"
    return row_json(prefix, pk)

def install_change_log(db: sqlite3.Connection, reinstall: bool = False) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS change_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT, table_name TEXT NOT NULL, op TEXT NOT NULL,
        pk TEXT NOT NULL, old_row TEXT, new_row TEXT, changed_at TEXT NOT NULL,
        processed INTEGER NOT NULL DEFAULT 0, attempts INTEGER NOT NULL DEFAULT 0, error TEXT
    )""")
    db.execute("CREATE INDEX IF NOT EXISTS idx_change_log_pending ON change_log(processed,id) WHERE processed=0")
    tables = [r["name"] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' AND name <> 'change_log'")]
    for table in tables:
        info = list(db.execute(f"PRAGMA table_info({qi(table)})")); cols = [r["name"] for r in info]; pk = [r["name"] for r in info if r["pk"]]
        if not pk:
            continue
        if reinstall:
            for suffix in ("ai", "au", "ad"):
                db.execute(f"DROP TRIGGER IF EXISTS {qi('trg_'+table+'_'+suffix)}")
        old_expr, new_expr = row_json("OLD", cols), row_json("NEW", cols)
        specs = [("ai", "INSERT", "I", "NULL", new_expr, pk_expr("NEW", pk)), ("au", "UPDATE", "U", old_expr, new_expr, pk_expr("NEW", pk)), ("ad", "DELETE", "D", old_expr, "NULL", pk_expr("OLD", pk))]
        for suffix, action, op, old, new, key in specs:
            db.execute(f"""CREATE TRIGGER IF NOT EXISTS {qi('trg_'+table+'_'+suffix)} AFTER {action} ON {qi(table)} BEGIN
                INSERT INTO change_log(table_name,op,pk,old_row,new_row,changed_at)
                VALUES ({json.dumps(table)},{json.dumps(op)},{key},{old},{new},datetime('now'));
            END""")
    db.commit()

def lineage(db: sqlite3.Connection, class_name: str) -> tuple[list[str], str]:
    parents = {r["name"]: r["super_class"] for r in db.execute("SELECT name,super_class FROM sys_db_object")}
    labels = {r["name"]: r["label"] for r in db.execute("SELECT name,label FROM sys_db_object")}
    result: list[str] = []; cur = class_name
    while cur:
        if cur in MAPPED_CI_TABLES and labels.get(cur): result.append(labels[cur])
        cur = parents.get(cur)
    result.reverse()
    service = {"Service","BusinessService","ServiceOffering","ApplicationService","TechnicalService","DiscoveredService","BusinessApplication","BusinessCapability"}
    application = {"Application","AppServer","WebServer","DatabaseInstance","PostgreSQL","MySQL","MSSQL","Oracle"}
    layer = "BusinessLayer" if any(x in service for x in result) else "ApplicationLayer" if any(x in application for x in result) else "InfrastructureLayer"
    return result, layer

def loaded_ids(db: sqlite3.Connection) -> set[str]:
    ids = {r["sys_id"] for r in db.execute("SELECT sys_id FROM cmdb_ci")}
    for table in ENTITY_LABELS:
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
            ids.update(r["sys_id"] for r in db.execute(f"SELECT sys_id FROM {qi(table)}"))
    return ids

def upsert_node(tx: Any, db: sqlite3.Connection, table: str, source: dict[str, Any]) -> None:
    props = resolve_choices(db, table, {k: v for k, v in source.items() if v is not None}); sid = str(props["sys_id"])
    if table == "cmdb_ci":
        labels, layer = lineage(db, props.get("sys_class_name", table)); label_text = ":".join(["CI"] + [x for x in labels if x != "CI"] + [layer])
        tx.run(f"MERGE (n:CI {{sys_id:$id}}) SET n=$props SET n:{label_text}", id=sid, props=props).consume()
    elif table in ENTITY_LABELS:
        label = ENTITY_LABELS[table]
        tx.run(f"MERGE (n:{label} {{sys_id:$id}}) SET n += $props SET n:OrganizationLayer", id=sid, props=props).consume()
    elif table.startswith("cmdb_ci_") or table == "service_offering":
        labels, layer = lineage(db, table); label_text = ":".join(["CI"] + [x for x in labels if x != "CI"] + [layer])
        tx.run(f"MERGE (n:CI {{sys_id:$id}}) SET n += $props SET n:{label_text}", id=sid, props=props).consume()

def delete_node(tx: Any, table: str, sid: str) -> None:
    if table == "cmdb_ci":
        tx.run("MATCH (n:CI {sys_id:$id}) DETACH DELETE n", id=sid).consume()
    elif table in ENTITY_LABELS:
        tx.run(f"MATCH (n:{ENTITY_LABELS[table]} {{sys_id:$id}}) DETACH DELETE n", id=sid).consume()

def refresh_references(tx: Any, db: sqlite3.Connection, table: str, sid: str) -> None:
    present = loaded_ids(db)
    for source_table, column, rel_type, target_label in REFERENCE_EDGES:
        if source_table != table or column not in columns(db, table):
            continue
        tx.run(f"MATCH (a {{sys_id:$sid}})-[r:{rel_type} {{via:$via}}]->() DELETE r", sid=sid, via=column).consume()
        current = db.execute(f"SELECT {qi(column)} AS target FROM {qi(table)} WHERE sys_id=?", (sid,)).fetchone()
        if current and current["target"]:
            tx.run(f"MERGE (a {{sys_id:$source}}) MERGE (b {{sys_id:$target}}) SET b:{target_label}, b.stub=$stub MERGE (a)-[:{rel_type} {{via:$via}}]->(b)", source=sid, target=current["target"], stub=current["target"] not in present, via=column).consume()

def apply_event(tx: Any, db: sqlite3.Connection, event: sqlite3.Row) -> None:
    table, op = event["table_name"], event["op"]
    old = json.loads(event["old_row"]) if event["old_row"] else {}
    new = json.loads(event["new_row"]) if event["new_row"] else {}
    data = old if op == "D" else new
    sid = str(data.get("sys_id") or event["pk"])
    if table in JOIN_TABLES:
        source_col, target_col, rel, source_label, target_label = JOIN_TABLES[table]
        tx.run(f"MATCH (a {{sys_id:$source}})-[r:{rel}]->(b {{sys_id:$target}}) DELETE r", source=data.get(source_col), target=data.get(target_col)).consume()
        if op != "D":
            tx.run(f"MERGE (a {{sys_id:$source}}) SET a:{source_label} MERGE (b {{sys_id:$target}}) SET b:{target_label} MERGE (a)-[:{rel}]->(b)", source=data[source_col], target=data[target_col]).consume()
        return
    if table == "cmdb_rel_ci":
        tx.run("MATCH ()-[r {sys_id:$id}]-() DELETE r", id=sid).consume()
        if op != "D" and data.get("parent") and data.get("child"):
            type_row = db.execute("SELECT name FROM cmdb_rel_type WHERE sys_id=?", (data.get("type"),)).fetchone(); snow = type_row["name"] if type_row else "Unknown"
            rel = REL_TYPES.get(snow, "".join(ch if ch.isalnum() else "_" for ch in snow.split("::")[0]).upper())
            tx.run(f"MERGE (a:CI {{sys_id:$p}}) MERGE (b:CI {{sys_id:$c}}) MERGE (a)-[r:{rel} {{sys_id:$id}}]->(b) SET r.snow_type=$snow,r.mapped=$mapped", p=data["parent"], c=data["child"], id=sid, snow=snow, mapped=snow in REL_TYPES).consume()
        return
    if table == "cmdb_ci" or table in ENTITY_LABELS or table.startswith("cmdb_ci_") or table == "service_offering":
        if op == "D":
            delete_node(tx, table, sid)
        else:
            current = db.execute(f"SELECT * FROM {qi(table)} WHERE sys_id=?", (sid,)).fetchone()
            if current:
                if table.startswith("cmdb_ci_") or table == "service_offering":
                    base=db.execute("SELECT * FROM cmdb_ci WHERE sys_id=?",(sid,)).fetchone()
                    if base: upsert_node(tx, db, "cmdb_ci", merged_ci_row(db,base))
                else: upsert_node(tx, db, table, dict(current))
                refresh_references(tx, db, table, sid)

def main() -> None:
    parser = argparse.ArgumentParser(); parser.add_argument("--reinstall", action="store_true"); parser.add_argument("--reset", action="store_true"); parser.add_argument("--check", action="store_true"); args = parser.parse_args()
    cfg = settings(); logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    db_path = Path(cfg["sqlite_path"])
    if not db_path.exists(): raise SystemExit(f"Missing {db_path}. Run: cd database && python init_db.py --force && python populate_db.py")
    lock = db_path.with_suffix(".sync.lock")
    try: fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.close(fd)
    except FileExistsError: raise SystemExit(f"A sync process is already running: {lock}")
    db = sqlite3.connect(db_path, timeout=30); db.row_factory = sqlite3.Row; db.execute("PRAGMA journal_mode=WAL"); db.execute("PRAGMA busy_timeout=30000"); install_change_log(db, args.reinstall)
    driver = GraphDatabase.driver(cfg["uri"], auth=(cfg["user"], cfg["password"]))
    try:
        try:
            driver.verify_connectivity()
        except AuthError as exc:
            raise SystemExit("Neo4j authentication failed. Set NEO4J_URI and NEO4J_PASSWORD in knowledge_graph/.env.") from exc
        except ServiceUnavailable as exc:
            raise SystemExit("Neo4j is unavailable. Start the Neo4j Desktop DBMS and check NEO4J_URI in knowledge_graph/.env.") from exc
        print(f"Neo4j: {cfg['uri']} user={cfg['user']} browser=http://localhost:7474")
        with driver.session(database=cfg["database"]) as session:
            if args.reset:
                session.run("MATCH (n) CALL { WITH n DETACH DELETE n } IN TRANSACTIONS").consume(); db.execute("UPDATE change_log SET processed=1,error=NULL"); db.commit()
            if session.run("MATCH (n) RETURN count(n) AS n").single()["n"] == 0:
                subprocess.run([sys.executable, str(ROOT / "load_graph.py")], check=True); db.execute("UPDATE change_log SET processed=1,error=NULL"); db.commit()
            if args.check:
                print("pending changes:", db.execute("SELECT count(*) FROM change_log WHERE processed=0").fetchone()[0])
                print("Neo4j nodes:", session.run("MATCH (n) RETURN count(n) AS n").single()["n"])
                for table, label in ENTITY_LABELS.items():
                    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                        sqlite_count=db.execute(f"SELECT count(*) FROM {qi(table)}").fetchone()[0]; neo_count=session.run(f"MATCH (n:{label}) RETURN count(n) AS n").single()["n"]; print(f"{table}: sqlite={sqlite_count} neo4j={neo_count}")
                print("cmdb_rel_ci:", db.execute("SELECT count(*) FROM cmdb_rel_ci").fetchone()[0], "Neo4j relationships:", session.run("MATCH ()-[r]->() RETURN count(r) AS n").single()["n"])
                return
            while True:
                events = db.execute("SELECT * FROM change_log WHERE processed=0 ORDER BY id LIMIT ?", (cfg["batch_size"],)).fetchall()
                if not events: time.sleep(cfg["poll_interval"]); continue
                for event in events:
                    try:
                        with session.begin_transaction() as tx: apply_event(tx, db, event)
                        db.execute("UPDATE change_log SET processed=1,attempts=attempts+1,error=NULL WHERE id=?", (event["id"],)); db.commit(); LOG.info("applied #%s %s %s pk=%s", event["id"], event["op"], event["table_name"], event["pk"])
                    except Exception as exc:
                        attempts=event["attempts"]+1; failed=attempts >= 3
                        db.execute("UPDATE change_log SET attempts=?,processed=?,error=? WHERE id=?", (attempts,1 if failed else 0,str(exc),event["id"])); db.commit(); LOG.exception("failed #%s attempt=%s%s", event["id"],attempts," (marked failed)" if failed else "")
    except KeyboardInterrupt: LOG.info("stopping")
    finally:
        driver.close(); db.close(); lock.unlink(missing_ok=True)
if __name__ == "__main__": main()
