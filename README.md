# CMDB Knowledge Graph

A synthetic ServiceNow-style CMDB stored in SQLite and loaded into Neo4j as a four-layer knowledge graph.

## Project structure

- [`database/`](database/) — SQLite schema, data generator, validator, and `cmdb.db` generation.
- [`knowledge_graph/`](knowledge_graph/) — Neo4j configuration, loader, mappings, exports, and Cypher queries.
- [`SETUP.md`](SETUP.md) — complete Windows setup instructions for PowerShell and Command Prompt.

## Quick start

After creating `knowledge_graph/.env`, the complete workflow can be started with:

```cmd
python run_pipeline.py
```

Use `python run_pipeline.py --rebuild-db` to regenerate SQLite. The script then validates SQLite, initializes and loads Neo4j, and starts the live sync mapper.

From the repository root:

```cmd
py -m venv .venv
.venv\Scripts\activate.bat
cd database
python init_db.py --db cmdb.db --force
python populate_db.py --db cmdb.db --seed 42 --scale small
python validate_db.py --db cmdb.db
cd ..\knowledge_graph
copy .env.example .env
python -m pip install -r requirements.txt
python init_graph.py
python load_graph.py
```

Start Neo4j Desktop before running the graph scripts and set the credentials in `knowledge_graph/.env`.

## Using the graph

Open Neo4j Browser and run:

```cypher
MATCH p=()-[r]->()
RETURN p
LIMIT 200;
```

The four layer labels are `BusinessLayer`, `ApplicationLayer`, `InfrastructureLayer`, and `OrganizationLayer`. Document-aligned analysis queries Q1–Q22 are in [`knowledge_graph/queries.cypher`](knowledge_graph/queries.cypher).

For live SQLite-to-Neo4j updates, run `python knowledge_graph/sync_changes.py` after the initial load. It installs change triggers and polls the queue; edit `database/cmdb.db` through Python `sqlite3` or DB Browser for SQLite to generate changes. See [`SETUP.md`](SETUP.md) for reset, check, and trigger-reinstallation commands.

## Outputs and Git

`load_graph.py` exports a local snapshot to `knowledge_graph/export/graph.json`. The SQLite database, `.env`, and graph export are ignored by Git; schema, scripts, mappings, and documentation remain commit-ready.
