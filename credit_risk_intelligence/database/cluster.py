"""Application-owned adapter to unchanged external PostgreSQL; no setup/migration."""
from pathlib import Path
import json, subprocess, sys
sys.dont_write_bytecode=True
APP_ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(APP_ROOT/'backend'))
import db_bootstrap
from config.runtime_paths import DATABASE_ROOT as ROOT
import psycopg
BIN=ROOT/'vendor/pgsql/bin';DATA=ROOT/'pgdata';PRIVATE=ROOT/'private';PORT=55432
LOGS=APP_ROOT/'.migration-runtime'

def private_config():
    # Consumed internally for existing DB operation; never logged or packaged.
    cfg=json.loads((PRIVATE/'runtime.json').read_text(encoding='utf8'))
    if cfg['host']!='127.0.0.1' or cfg['port']!=PORT or cfg['retention_hours']!=24:
        raise RuntimeError('Existing local database configuration mismatch')
    return cfg

def connect(database='postgres',autocommit=False):
    if database not in ['postgres','m31882_academic_m3','m31882_test_m3']:
        raise ValueError('Dedicated databases only')
    cfg=private_config()
    return psycopg.connect(host='127.0.0.1',port=PORT,user='m31882_owner',password=cfg['owner_password'],
        dbname=database,connect_timeout=2,autocommit=autocommit)

def child(args):
    LOGS.mkdir(exist_ok=True)
    with (LOGS/'database-commands.log').open('ab') as log:
        result=subprocess.run([str(a) for a in args],stdout=log,stderr=log,creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError('Existing project PostgreSQL operation failed; inspect application database operation log')

def start():
    if not DATA.resolve().is_relative_to(ROOT.resolve()) or not (DATA/'PG_VERSION').exists():
        raise RuntimeError('Invalid existing project data directory; no initialization attempted')
    status=subprocess.run([str(BIN/'pg_ctl.exe'),'-D',str(DATA),'status'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if status.returncode==0:return
    LOGS.mkdir(exist_ok=True)
    child([BIN/'pg_ctl.exe','-D',DATA,'-l',LOGS/'postgres.log','-w','-t','15','start'])

def stop():
    if not DATA.resolve().is_relative_to(ROOT.resolve()) or not (DATA/'PG_VERSION').exists():
        raise RuntimeError('Invalid existing project data directory')
    status=subprocess.run([str(BIN/'pg_ctl.exe'),'-D',str(DATA),'status'],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if status.returncode==0:
        child([BIN/'pg_ctl.exe','-D',DATA,'-m','fast','-w','-t','15','stop'])

if __name__=='__main__':
    command=sys.argv[1] if len(sys.argv)>1 else 'status'
    if command=='start':start();print('Existing external project-local database started')
    elif command=='stop':stop();print('Existing external project-local database stopped')
    elif command=='status':
        with connect() as conn:print(json.dumps({'ready':True,'version':conn.execute('SHOW server_version').fetchone()[0],'port':PORT}))
    else:raise SystemExit('Only start, stop or status; no initialization or migration in M5A')
