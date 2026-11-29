# CMDB to Neo4j knowledge graph

This pipeline reads the SQLite database in `../database/cmdb.db` and writes to a local Neo4j Desktop database. `queries.cypher` contains the document-aligned Q1-Q22 acceptance queries.

1. Install Neo4j Desktop, create and start a local DBMS, and note its connection URI (normally `://localhost:7687`) and password.
2. Copy  to `.env` and fill in `NEO4J_PASSWORD`.
3. Install dependencies: `python -m pip install -r requirements.txt`.
4. Initialize constraints and indexes: `python init_graph.py`.
5. Load data: `python load_graph.py`.

After a normal load, the graph is automatically exported to `knowledge_graph/export/graph.json`. This directory is ignored by Git, so the local knowledge-base snapshot is not pushed to GitHub. To export without reloading, run `python export_graph.py`.

Use `python load_graph.py --dry-run` to inspect the planned load. The loader is safe to rerun with `MERGE`; it loads entity nodes, full CI properties and lineage labels, four layer labels, `cmdb_rel_ci` edges, reference-field edges, and the `sys_user_grmember`/`svc_ci_assoc` association edges. Unknown relationship types become derived Neo4j types with `mapped=false`; missing targets become `stub=true` nodes.

Verification queries:

```cypher
MATCH (n) RETURN labels(n)[0] AS l, count(*) ORDER BY 2 DESC;
MATCH ()-[r]->() RETURN type(r), count(*) ORDER BY 2 DESC;
MATCH p=(s:BusinessService)-[*1..10]->(h:ESXServer) RETURN p LIMIT 25;
```

## Four graph layers

`load_graph.py` assigns additive layer labels while preserving the original class labels:

- `BusinessLayer`: services and service offerings
- `ApplicationLayer`: business applications, application servers, web servers, and Tomcat
- `InfrastructureLayer`: remaining CIs such as servers, VMs, ESX, switches, and firewalls
- `OrganizationLayer`: companies, locations, departments, cost centers, users, groups, and models

Validate the layers with:

```cypher
MATCH (n)
UNWIND labels(n) AS layer
WITH layer, count(*) AS total
WHERE layer IN ['BusinessLayer','ApplicationLayer','InfrastructureLayer','OrganizationLayer']
RETURN layer, total ORDER BY layer;

MATCH (s:BusinessLayer)
WHERE NOT (s)-[]-(a:ApplicationLayer)
RETURN s;

MATCH (a:ApplicationLayer)
WHERE NOT (a)-[]-(i:InfrastructureLayer)
RETURN a;
```

## Live SQLite-to-Neo4j sync

After the initial load, start the mapper with `python sync_changes.py`. It installs an idempotent `change_log` queue and introspected INSERT/UPDATE/DELETE triggers, then polls for changes. Use `python sync_changes.py --reinstall` after a schema change, `--reset` to wipe/reload, or `--check` to inspect pending changes. In another terminal, edit the SQLite database through Python's built-in `sqlite3` module or DB Browser for SQLite. Only one mapper instance is supported and polling adds up to the configured interval of latency.
