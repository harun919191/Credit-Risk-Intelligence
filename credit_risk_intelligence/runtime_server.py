"""Launcher entry point: unchanged accepted app, explicit local storage identity."""
import argparse
import os
from pathlib import Path
import sys

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--database', choices=['m31882_academic_m3'], required=True)
    args = parser.parse_args()
    os.environ['FYP_STORAGE_ENABLED'] = '1'
    os.environ['FYP_STORAGE_DATABASE'] = args.database
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parent / 'backend'))
    from app import app
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8000, workers=1, access_log=False, log_level='warning')
