"""One-command setup and startup for the SQLite -> Neo4j CMDB pipeline."""
from __future__ import annotations
import argparse, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_DIR = ROOT / "database"
GRAPH_DIR = ROOT / "knowledge_graph"
DB_PATH = DB_DIR / "cmdb.db"

def run(*args: str, cwd: Path = ROOT) -> None:
    print("\n>", " ".join(args))
    subprocess.run(list(args), cwd=cwd, check=True)

def main() -> None:
    parser = argparse.ArgumentParser(description="Build the CMDB, load Neo4j, then start live sync.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--scale", choices=("small", "medium", "large"), default="small")
    parser.add_argument("--rebuild-db", action="store_true", help="Delete and regenerate the SQLite database.")
    parser.add_argument("--skip-install", action="store_true", help="Skip pip dependency installation.")
    args = parser.parse_args()
    env_file = GRAPH_DIR / ".env"
    if not env_file.exists():
        raise SystemExit(f"Missing {env_file}. Copy .env.example to .env and fill in Neo4j settings first.")
    python = sys.executable
    if not args.skip_install:
        run(python, "-m", "pip", "install", "-r", "requirements.txt", cwd=GRAPH_DIR)
    if args.rebuild_db or not DB_PATH.exists():
        init_args = [python, "init_db.py", "--db", str(DB_PATH)]
        if args.rebuild_db: init_args.append("--force")
        run(*init_args, cwd=DB_DIR)
        run(python, "populate_db.py", "--db", str(DB_PATH), "--seed", str(args.seed), "--scale", args.scale, cwd=DB_DIR)
    else:
        print(f"Using existing SQLite database: {DB_PATH}")
    run(python, "validate_db.py", "--db", str(DB_PATH), cwd=DB_DIR)
    run(python, "init_graph.py", cwd=GRAPH_DIR)
    run(python, "load_graph.py", cwd=GRAPH_DIR)
    print("\nInitial load complete. Starting live sync; press Ctrl+C to stop.")
    run(python, "sync_changes.py", "--reinstall", cwd=GRAPH_DIR)

if __name__ == "__main__":
    try: main()
    except KeyboardInterrupt: print("\nPipeline stopped.")
