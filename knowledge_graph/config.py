from __future__ import annotations
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
def load_env() -> None:
    p = ROOT / '.env'
    if p.exists():
        for line in p.read_text(encoding='utf8').splitlines():
            line=line.strip()
            if line and not line.startswith('#') and '=' in line:
                k,v=line.split('=',1); os.environ.setdefault(k.strip(),v.strip())
def settings() -> dict[str, object]:
    load_env(); required=['SQLITE_PATH','NEO4J_URI','NEO4J_USER','NEO4J_PASSWORD','NEO4J_DATABASE','BATCH_SIZE','WIPE_ON_INIT']
    missing=[k for k in required if not os.getenv(k) or os.getenv(k)=='change_me']
    if missing: raise RuntimeError('Missing or placeholder settings: '+', '.join(missing)+'; copy .env.example to .env')
    try: batch=int(os.environ['BATCH_SIZE'])
    except ValueError as e: raise RuntimeError('BATCH_SIZE must be an integer') from e
    return {'sqlite_path':str((ROOT / os.environ['SQLITE_PATH']).resolve()), 'uri':os.environ['NEO4J_URI'], 'user':os.environ['NEO4J_USER'], 'password':os.environ['NEO4J_PASSWORD'], 'database':os.environ['NEO4J_DATABASE'], 'batch_size':batch, 'wipe':os.environ['WIPE_ON_INIT'].lower() in ('1','true','yes')}
