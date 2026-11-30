"""Local-only standard-library dashboard; read-only CI checks; separately approved fixture draft publication."""
import json, os, secrets, shutil, socket, subprocess, sys, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from sentinel.jobs import Manager, RUN_KEY, load_reports
from sentinel.config import ROOT, RUNS, load_env_file, number, redact

TOKEN = secrets.token_urlsafe(32)


class ExclusiveHTTPServer(ThreadingHTTPServer):
    """Prevent stale duplicate servers from sharing loopback port 8765 on Windows."""
    allow_reuse_address = False

    def server_bind(self):
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class Handler(BaseHTTPRequestHandler):
    timeout = 10

    def send(self, code, data, typ='application/json'):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(code)
        self.send_header('Content-Type', typ)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header(
            'Content-Security-Policy',
            "default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def valid_host(self):
        return self.headers.get('Host') in ('127.0.0.1:8765', 'localhost:8765')

    def do_GET(self):
        if not self.valid_host():
            return self.send(403, {'error': 'Invalid host'})
        path = urllib.parse.urlsplit(self.path).path
        if path in ('/', '/style.css', '/app.js'):
            file, typ = {
                '/': ('audit_viewer.html', 'text/html; charset=utf-8'),
                '/style.css': ('style.css', 'text/css'),
                '/app.js': ('app.js', 'application/javascript'),
            }[path]
            return self.send(200, (ROOT / 'web' / file).read_bytes(), typ)
        if path == '/api/state':
            return self.send(200, {**self.server.manager.state(), 'csrf': TOKEN})
        if path == '/health':
            return self.send(200, {'status': 'ok', 'mode': 'zero-budget fixture and CI preview dashboard'})
        if path.startswith('/api/passport/'):
            job = path.rsplit('/', 1)[-1]
            if RUN_KEY.fullmatch(job):
                file = RUNS / job / 'passport.json'
                if file.is_file() and not file.is_symlink() and not file.parent.is_symlink():
                    report = next((r for r in load_reports(RUNS) if r['run_key'] == job), None)
                    if report is not None:
                        return self.send(200, report)
        self.send(404, {'error': 'Not found'})

    def do_POST(self):
        if (
            not self.valid_host()
            or self.headers.get('X-Sentinel-Token') != TOKEN
            or self.headers.get('Origin') not in ('http://127.0.0.1:8765', 'http://localhost:8765')
        ):
            return self.send(403, {'error': 'Invalid local request'})
        try:
            if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length', [])) != 1 or self.headers.get_content_type() != 'application/json':
                raise ValueError('Expected bounded JSON request')
            n = int(self.headers.get('Content-Length', '0'))
            if not 0 <= n <= 4096:
                raise ValueError('Invalid body length')
            obj = json.loads(self.rfile.read(n) or b'{}')
            m = self.server.manager
            if not isinstance(obj, dict):
                raise ValueError('Expected JSON object')
            if self.path == '/api/start':
                result = {'job_id': m.start(obj.get('case'), obj.get('hostile') is True, obj.get('runner', 'fixture'))}
            elif self.path == '/api/model':
                result = {'job_id': m.start_model(obj.get('case'), obj.get('confirmed') is True)}
            elif self.path == '/api/live-model':
                result = {'job_id': m.start_live_model(obj.get('case'), obj.get('confirmed') is True)}
            elif self.path == '/api/ci':
                result = {'job_id': m.start_ci(obj.get('watch') is True, live_ai=obj.get('live_ai') is True)}
            elif self.path == '/api/publish':
                result = {'job_id': m.start_publish(obj.get('run_key'), obj.get('confirmation'), obj.get('patch_hash'))}
            elif self.path == '/api/preferences':
                m.save_preferences(obj.get('history_limit'), obj.get('memory_limit'))
                result = {'ok': True}
            elif self.path == '/api/review-memory':
                m.remember_review(obj.get('run_key'), obj.get('patch_hash'), obj.get('confirmation'))
                result = {'ok': True}
            elif self.path == '/api/stop':
                m.stop()
                result = {'ok': True}
            elif self.path == '/api/reset':
                m.reset()
                result = {'ok': True}
            else:
                return self.send(404, {'error': 'Not found'})
            self.send(200, result)
        except (ValueError, TypeError, AttributeError) as e:
            self.send(400, {'error': redact(str(e))[:300]})


if __name__ == '__main__':
    load_env_file(ROOT / '.env')
    try:
        server = ExclusiveHTTPServer(('127.0.0.1', 8765), Handler)
    except OSError as exc:
        print(f'ERROR: Port 127.0.0.1:8765 is already in use ({exc}).', file=sys.stderr, flush=True)
        print('Close the older SentinelPatch server window first, then start python app.py again.', file=sys.stderr, flush=True)
        raise SystemExit(1)
    server.manager = Manager()
    server.manager.recover()

    from sentinel.ai_backend import live_ai_status
    ai = live_ai_status()
    app_budget = number('SENTINEL_APP_BUDGET', 0)
    docker_ok = bool(shutil.which('docker'))
    image_name = os.getenv('SENTINEL_DOCKER_IMAGE', 'sentinelpatch-runner:local')
    daemon_ok = False
    image_ok = False
    if docker_ok:
        try:
            d_info = subprocess.run(['docker', 'info'], capture_output=True, timeout=5)
            daemon_ok = d_info.returncode == 0
            if daemon_ok:
                r = subprocess.run(['docker', 'image', 'inspect', image_name], capture_output=True, timeout=5)
                image_ok = r.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            pass
    server.manager.docker_status = (
        f'ready ({image_name})' if image_ok else (
            f'image missing ({image_name})' if daemon_ok else (
                'daemon offline (auto-starts on run)' if docker_ok else 'not found'
            )
        )
    )
    ci_state = server.manager.state()
    print('SentinelPatch: http://127.0.0.1:8765', flush=True)
    print(f'  Live AI : {"ENABLED" if (ai["ready"] and app_budget > 0) else "disabled"} ({ai["provider"]}/{ai["model"]}, budget=${app_budget})', flush=True)
    print(f'  Docker  : {"CLI ready" if docker_ok else "not found"} | image {image_name}: {"READY" if image_ok else "missing (run: docker build -t " + image_name + " .)"}', flush=True)
    print(f'  GitHub  : {ci_state["remote"] or "not configured"}', flush=True)
    server.serve_forever()
