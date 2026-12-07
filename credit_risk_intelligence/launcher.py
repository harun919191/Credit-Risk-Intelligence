"""Local Windows launcher. No installation, model changes or dataset access.

Process ownership is a PID + creation-time + executable + exact argument check,
never merely a port number. Mutable receipts/logs are not model identity assets.
"""
from pathlib import Path
import contextlib
import ctypes
import hashlib
import importlib.util
import json
import msvcrt
import os
import subprocess
import sys
import time
import urllib.request
from config.runtime_paths import DATABASE_ROOT

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
RUNTIME = ROOT / '.migration-runtime'
STATE = RUNTIME / 'state.json'
PYTHON = Path(sys.executable)
NODE = Path.home() / '.cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe'
VITE = ROOT / 'frontend/node_modules/vite/bin/vite.js'
VITE_CONFIG = ROOT / 'frontend/vite.config.ts'
SERVER = ROOT / 'runtime_server.py'
DATABASE = 'm31882_academic_m3'
URL = 'http://127.0.0.1:5173'
NO_WINDOW = subprocess.CREATE_NO_WINDOW


def emit(message):
    print(message, flush=True)
    RUNTIME.mkdir(exist_ok=True)
    with (RUNTIME / 'launcher.log').open('a', encoding='utf8') as log:
        log.write(time.strftime('%Y-%m-%d %H:%M:%S ') + message + '\n')


def norm(value):
    return os.path.normcase(os.path.abspath(value))


def arguments(command):
    count = ctypes.c_int()
    split = ctypes.windll.shell32.CommandLineToArgvW
    split.restype = ctypes.POINTER(ctypes.c_wchar_p)
    split.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_int)]
    pointer = split(command or '', ctypes.byref(count))
    try:
        return [pointer[i] for i in range(count.value)]
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(pointer, ctypes.c_void_p))


def processes():
    script = "Get-CimInstance Win32_Process | ForEach-Object { [pscustomobject]@{pid=$_.ProcessId;exe=$_.ExecutablePath;command=$_.CommandLine;created=$_.CreationDate.ToUniversalTime().Ticks.ToString()} } | ConvertTo-Json -Compress"
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', script],
                            capture_output=True, encoding='utf8', check=True, creationflags=NO_WINDOW)
    rows = json.loads(result.stdout.lstrip('\ufeff') or '[]')
    return {int(row['pid']): row for row in rows}


def listeners():
    result = subprocess.run(['netstat.exe', '-ano', '-p', 'tcp'], capture_output=True,
                            text=True, check=True, creationflags=NO_WINDOW)
    ports = {8000: set(), 5173: set(), 55432: set()}
    for line in result.stdout.splitlines():
        fields = line.split()
        if len(fields) == 5 and fields[0] == 'TCP' and fields[3] == 'LISTENING':
            address, _, port = fields[1].rpartition(':')
            if port.isdigit() and int(port) in ports:
                ports[int(port)].add((int(fields[4]), address))
    return ports


def owned(row, kind):
    if not row or not row.get('exe') or not row.get('command'):
        return False
    args = arguments(row['command'])
    expected = ([str(PYTHON), '-B', str(SERVER), '--database', DATABASE] if kind == 'backend' else
                [str(NODE), str(VITE), '--config', str(VITE_CONFIG), '--host', '127.0.0.1', '--port', '5173', '--strictPort'])
    # Exact full arguments avoid a foreign process merely mentioning an M5A path.
    return norm(row['exe']) == norm(expected[0]) and len(args) == len(expected) and all(
        norm(a) == norm(b) if i in ([0, 2] if kind == 'backend' else [0, 1, 3]) else a == b
        for i, (a, b) in enumerate(zip(args, expected)))


def identity(row):
    return {k: row[k] for k in ['pid', 'created', 'exe', 'command']}


def same(row, receipt):
    return bool(row and receipt and all(row.get(k) == receipt.get(k) for k in ['pid', 'created', 'exe', 'command']))


def json_get(path):
    with urllib.request.urlopen('http://127.0.0.1:8000' + path, timeout=2) as response:
        return json.load(response)


def ready(kind):
    if kind == 'frontend':
        with urllib.request.urlopen(URL, timeout=2) as response:
            return response.status == 200 and 'Credit Risk Intelligence' in response.read().decode('utf8')
    registry = json.loads((ROOT / 'backend/assets/registry.json').read_text())
    models = json_get('/api/v1/models')
    candidate = next((row for row in models if row['bundle_id'] == registry['bundle_id']), {})
    storage = json_get('/api/v1/storage')
    return (json_get('/api/v1/health/ready').get('ready') is True and
            all(candidate.get(k) == registry[k] for k in ['contract_id', 'policy_id', 'threshold', 'explainer_id']) and
            candidate.get('serving_approved') is True and storage.get('enabled') is True and
            storage.get('available') is True and storage.get('policy_id') == 'academic-history-24h-v1' and
            storage.get('retention_hours') == 24 and storage.get('inputs_retained') is False)


def wait_ready(kind, child=None):
    end = time.monotonic() + 35
    while time.monotonic() < end:
        if child is not None and child.poll() is not None:
            raise RuntimeError(f'{kind} exited before readiness. Read .migration-runtime/{kind}.log.')
        try:
            if ready(kind):
                return
        except (OSError, ValueError, KeyError, StopIteration):
            pass
        time.sleep(.2)
    raise RuntimeError(f'{kind} did not become ready within 35 seconds. Read .migration-runtime/{kind}.log; check assets and PostgreSQL.')


def cluster():
    source = ROOT / 'database/cluster.py'
    spec = importlib.util.spec_from_file_location('m5a_launcher_cluster', source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check_files():
    required = [NODE, PYTHON, VITE, VITE_CONFIG, SERVER, DATABASE_ROOT / 'pgdata/PG_VERSION',
                DATABASE_ROOT / 'vendor/pgsql/bin/pg_ctl.exe',
                DATABASE_ROOT / 'private/runtime.json']
    for path in required:
        if not path.is_file():
            raise RuntimeError(f'Required existing local dependency is missing: {path}. Restore the accepted sibling environment; no installation was attempted.')
    manifest = json.loads((ROOT / 'SHA256SUMS.json').read_text())['files']
    required_entries = {'runtime_server.py', 'launcher.py', 'Start-FYP.cmd', 'Stop-FYP.cmd', 'Start-Backend.ps1', 'Start-Frontend.ps1', 'frontend/index.html',
                        'frontend/vite.config.ts', 'frontend/package.json', 'backend/assets/registry.json'}
    if not required_entries.issubset(manifest):
        raise RuntimeError('M5A launcher manifest is incomplete. Restore the verified correction-pass manifest.')
    # Check only executable/config/runtime assets, never discover original datasets.
    for name, expected in manifest.items():
        if (name.startswith(('backend/f4_runtime/', 'backend/assets/', 'backend/case_assets/', 'backend/global_assets/', 'backend/persistence_assets/', 'frontend/src/', 'frontend/public/', 'config/', 'database/')) or (name.startswith('backend/') and name.endswith('.py')) or
                name in required_entries):
            path = ROOT / name
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected['sha256']:
                raise RuntimeError(f'M5A integrity mismatch: {name}. Restore the verified M5A file before starting.')


def read_state():
    try:
        return json.loads(STATE.read_text())
    except FileNotFoundError:
        return {}
    except ValueError:
        raise RuntimeError('Launcher receipt is unreadable. No process was stopped. Preserve .migration-runtime/state.json for inspection.')


def write_state(state):
    RUNTIME.mkdir(exist_ok=True)
    temp = RUNTIME / 'state.tmp'
    temp.write_text(json.dumps(state, indent=2), encoding='utf8')
    temp.replace(STATE)


def verify_ports(rows):
    found = {}
    for kind, port in [('backend', 8000), ('frontend', 5173)]:
        entries = listeners()[port]
        if not entries:
            continue
        pids = {pid for pid, address in entries}
        if len(pids) != 1 or any(address != '127.0.0.1' for _, address in entries):
            raise RuntimeError(f'Port {port} is occupied by an unverified or non-local listener. Nothing occupying that port will be stopped.')
        row = rows.get(next(iter(pids)))
        if not owned(row, kind):
            raise RuntimeError(f'Port {port} belongs to another or unverified service. Close its own window/launcher first. M5A will not kill it or start a duplicate.')
        found[kind] = identity(row)
    return found


def start_process(kind):
    command = ([str(PYTHON), '-B', str(SERVER), '--database', DATABASE] if kind == 'backend' else
               [str(NODE), str(VITE), '--config', str(VITE_CONFIG), '--host', '127.0.0.1', '--port', '5173', '--strictPort'])
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUTF8': '1'}
    with (RUNTIME / f'{kind}.log').open('ab') as log:
        return subprocess.Popen(command, cwd=ROOT / ('backend' if kind == 'backend' else 'frontend'), env=env,
                                stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=NO_WINDOW, close_fds=True)


def stop_process(kind, receipt):
    row = processes().get(receipt['pid'])
    if not same(row, receipt) or not owned(row, kind):
        emit(f'{kind}: original process absent or identity changed; no termination performed.')
        return
    # Reopen by PID with terminate + query rights and compare native process creation
    # time before terminating the handle, closing the PID-reuse race after CIM lookup.
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x100001 | 0x1000, False, row['pid'])
    if not handle:
        raise RuntimeError(f'Cannot safely open {kind} process. Close its own application window.')
    kernel.GetProcessTimes.argtypes = [ctypes.c_void_p] + [ctypes.c_void_p] * 4
    kernel.TerminateProcess.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    try:
        created, exited, kern, user = (ctypes.c_ulonglong() for _ in range(4))
        if not kernel.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited), ctypes.byref(kern), ctypes.byref(user)):
            raise RuntimeError('Unable to recheck process creation time; no termination performed.')
        # CIM DateTime ticks use year 1; FILETIME uses 1601. CIM resolution is microseconds.
        if abs((created.value + 504911232000000000) - int(row['created'])) > 10:
            raise RuntimeError('Process identity changed during stop; no termination performed.')
        if not kernel.TerminateProcess(handle, 0):
            raise RuntimeError(f'{kind} termination failed; database left running.')
        if kernel.WaitForSingleObject(handle, 5000) != 0:
            raise RuntimeError(f'{kind} has not stopped; database left running.')
        emit(f'{kind}: stopped verified M5A process {row["pid"]}.')
    finally:
        kernel.CloseHandle(handle)


def safe_stop_database(db, state):
    receipt = state.get('database_started')
    if not receipt:
        emit('PostgreSQL: left running if present; this launcher did not start it.')
        return
    rows = processes()
    if not same(rows.get(receipt['pid']), receipt):
        emit('PostgreSQL: original server absent or identity changed; no stop performed.')
        state.pop('database_started', None)
        return
    # Other FYP inference processes may be between DB requests. Conservatively keep DB.
    for row in rows.values():
        cmd = row.get('command') or ''
        if (row['pid'] != os.getpid() and row.get('exe') and Path(row['exe']).name.lower().startswith('python') and
                any(Path(arg).name.lower() in ['app.py', 'runtime_server.py'] for arg in arguments(cmd))):
            emit('PostgreSQL: retained because another FYP inference process may need it.')
            return
    with db.connect() as conn:
        clients = conn.execute("SELECT count(*) FROM pg_stat_activity WHERE backend_type='client backend' AND pid<>pg_backend_pid()").fetchone()[0]
    if clients:
        emit('PostgreSQL: retained because another database client is connected.')
        return
    db.stop()
    state.pop('database_started', None)
    emit('PostgreSQL: safely stopped the launcher-started project cluster; records preserved.')


def start(no_browser=False):
    check_files()
    state = read_state()
    existing = verify_ports(processes())  # Reject foreign ports before starting anything.
    new = {}
    new_children = {}
    db = cluster()
    try:
        port = listeners()[55432]
        if not port:
            db.start()
            pid = int((db.DATA / 'postmaster.pid').read_text().splitlines()[0])
            row = processes().get(pid)
            if not row or norm(row['exe']) != norm(db.BIN / 'postgres.exe'):
                raise RuntimeError('Project PostgreSQL process identity could not be verified.')
            state['database_started'] = identity(row)
            write_state(state)
            emit('PostgreSQL: started the existing project-local cluster.')
        with db.connect(DATABASE) as conn:
            schema = conn.execute('SELECT version,cluster_identity,retention_hours FROM m31882.schema_meta').fetchone()
        cfg = db.private_config()
        if not schema or schema[0] != 1 or str(schema[1]) != cfg['cluster_identity'] or schema[2] != 24:
            raise RuntimeError('Existing database schema/cluster identity or retention mismatch. No migration attempted.')
        for kind in ['backend', 'frontend']:
            if kind in existing:
                wait_ready(kind)
                state[kind] = existing[kind]
                emit(f'{kind}: reused compatible verified M5A service; no duplicate started.')
            else:
                child = start_process(kind)
                # Retain the native Popen handle before any fallible CIM/readiness
                # check, so even metadata-query failure cannot orphan our child.
                new_children[kind] = child
                row = processes().get(child.pid)
                if not owned(row, kind):
                    # Popen is a handle to this exact new child, safe even if CIM fails.
                    if child.poll() is None:
                        child.terminate(); child.wait(timeout=5)
                    raise RuntimeError(f'{kind}: new process identity could not be verified.')
                new[kind] = identity(row)
                state[kind] = new[kind]
                write_state(state)
                wait_ready(kind, child)
                emit(f'{kind}: real readiness checks passed.')
        # Readiness must still be true for both at the end of the transaction.
        if not all(ready(kind) for kind in ['backend', 'frontend']):
            raise RuntimeError('Service readiness changed before launch completed.')
        write_state(state)
        if not no_browser:
            os.startfile(URL)
            emit('Opened the browser at ' + URL)
        else:
            emit('Browser opening suppressed by explicit test option.')
        emit('Credit Risk Intelligence is ready. Double-click Stop-FYP.cmd when finished.')
        return state
    except BaseException:
        # Existing reused services are deliberately excluded from failed-launch cleanup.
        for kind, child in reversed(list(new_children.items())):
            # On Windows Popen retains the exact process handle, not a reused PID.
            if child.poll() is None:
                child.terminate(); child.wait(timeout=5)
                emit(f'{kind}: cleaned the exact newly started child after failed launch.')
            state.pop(kind, None)
        try:
            safe_stop_database(db, state)
        except Exception:
            emit('PostgreSQL: retained because safe shutdown could not be verified; use Stop-FYP.cmd after resolving the reported error.')
        write_state(state)
        raise


def stop():
    state = read_state()
    rows = processes()
    for kind, port in [('frontend', 5173), ('backend', 8000)]:
        receipt = state.get(kind)
        # Recover an explicitly identified M5A launcher service even if the receipt was lost.
        if not receipt:
            pids = {pid for pid, _ in listeners()[port]}
            if len(pids) == 1:
                row = rows.get(next(iter(pids)))
                if owned(row, kind):
                    receipt = identity(row)
        if receipt:
            stop_process(kind, receipt)
            state.pop(kind, None)
        else:
            emit(f'{kind}: no verified M5A service to stop. Unrelated listeners are untouched.')
    safe_stop_database(cluster(), state)
    write_state(state)
    emit('M5A shutdown finished. Database contents, credentials and cluster files preserved.')


@contextlib.contextmanager
def locked():
    RUNTIME.mkdir(exist_ok=True)
    with (RUNTIME / 'operation.lock').open('a+b') as lock:
        lock.seek(0); lock.write(b'0'); lock.flush(); lock.seek(0)
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise RuntimeError('Another M5A start/stop is in progress. Wait for its message, then retry.')
        try:
            yield
        finally:
            lock.seek(0); msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)


if __name__ == '__main__':
    try:
        with locked():
            if sys.argv[1:] == ['start']:
                start(no_browser=os.environ.get('FYP_LAUNCHER_NO_BROWSER') == '1')
            elif sys.argv[1:] == ['stop']:
                stop()
            else:
                raise RuntimeError('Use Start-FYP.cmd or Stop-FYP.cmd.')
    except Exception as exc:
        emit('ERROR: ' + str(exc))
        emit('No unrelated service will be terminated. Logs: ' + str(RUNTIME))
        sys.exit(1)
