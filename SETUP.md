# CMDB Knowledge Graph Setup

These are the steps to run the project after cloning it on a new system.

For a single-command setup after creating `knowledge_graph/.env`, run from the repository root:

```cmd
python run_pipeline.py
```

This installs dependencies, generates the SQLite database if missing, validates it, initializes and loads Neo4j, and starts live synchronization. To regenerate the SQLite database:

```cmd
python run_pipeline.py --rebuild-db --seed 42 --scale small
```

## 1. Create the Python environment

From the repository root:

PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Command Prompt (`cmd.exe`):

```cmd
py -m venv .venv
.venv\Scripts\activate.bat
```

## 2. Generate and validate the SQLite CMDB

PowerShell:

```powershell
cd database
python init_db.py --db cmdb.db --force
python populate_db.py --db cmdb.db --seed 42 --scale small
python validate_db.py --db cmdb.db
```

Command Prompt (`cmd.exe`):

```cmd
cd database
python init_db.py --db cmdb.db --force
python populate_db.py --db cmdb.db --seed 42 --scale small
python validate_db.py --db cmdb.db
```

The validator should finish with:

```text
RESULT PASS
```

## 3. Start Neo4j

Install Neo4j Desktop, create a local DBMS, and start it. Note the:

- Neo4j URI, normally `neo4j://127.0.0.1:7687`
- Username, normally `neo4j`
- Password
- Database name, normally `neo4j`

## 4. Configure the graph loader

PowerShell:

```powershell
cd ..\knowledge_graph
Copy-Item .env.example .env
notepad .env
```

Command Prompt (`cmd.exe`):

```cmd
cd ..\knowledge_graph
copy .env.example .env
notepad .env
```

Set the credentials in `.env`:

```env
SQLITE_PATH=../database/cmdb.db
NEO4J_URI=neo4j://127.0.0.1:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
NEO4J_DATABASE=neo4j
BATCH_SIZE=1000
WIPE_ON_INIT=false
```

## 5. Install dependencies

PowerShell or Command Prompt:

```cmd
python -m pip install -r requirements.txt
```

## 6. Initialize and load Neo4j

PowerShell or Command Prompt:

```cmd
python init_graph.py
python load_graph.py
```

The loader also exports a local snapshot to:

```text
knowledge_graph/export/graph.json
```

That export directory is ignored by Git.

## 7. View the graph

Open Neo4j Browser and run:

```cypher
MATCH p=()-[r]->()
RETURN p
LIMIT 200;
```

To view layer counts:

```cypher
MATCH (n)
UNWIND labels(n) AS layer
WITH layer, count(*) AS total
WHERE layer IN [
  'BusinessLayer',
  'ApplicationLayer',
  'InfrastructureLayer',
  'OrganizationLayer'
]
RETURN layer, total;
```

The document-aligned analysis queries are in `knowledge_graph/queries.cypher`.

## 8. Commit the project to GitHub

The generated SQLite database and local Neo4j export are intentionally excluded by `.gitignore`. From the repository root, run:

```cmd
git status
git add .gitignore SETUP.md database knowledge_graph
git commit -m "Add CMDB database and knowledge graph pipeline"
git push origin main
```

The GitHub repository will include the source/configuration files, including `database/schema.sql`, but not:

```text
database/cmdb.db
knowledge_graph/.env
knowledge_graph/export/
```

If the repository uses a different branch, replace `main` in the push command with that branch name.

## Live SQLite-to-Neo4j sync

After the initial `load_graph.py` run, start the mapper:

```cmd
cd knowledge_graph
python sync_changes.py
```

In a second Command Prompt, edit `database\cmdb.db` through Python's built-in `sqlite3` module or DB Browser for SQLite. The mapper will process the resulting change-log events.

Use `python sync_changes.py --reset` to wipe and reload, `--check` to inspect pending changes, and `--reinstall` to recreate triggers after a schema change. Only one mapper instance is supported and polling normally adds up to one second of latency.

## Final step: run the complete pipeline

After creating and filling in `knowledge_graph\.env`, you can run the complete workflow from the repository root with one command:

```cmd
python run_pipeline.py
```

This installs dependencies, generates the SQLite database if it does not exist, validates it, initializes Neo4j, loads the graph, and starts live synchronization. To regenerate the SQLite database from scratch:

```cmd
python run_pipeline.py --rebuild-db --seed 42 --scale small
```

Press `Ctrl+C` to stop the live synchronization process.
