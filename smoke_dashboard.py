"""Loopback HTTP smoke test; run while port 8765 is free."""
import json, time, urllib.request, urllib.error, tempfile
from pathlib import Path
from unittest.mock import patch
from sentinel.jobs import Manager
from http.server import ThreadingHTTPServer
from threading import Thread
import app


def main():
    with tempfile.TemporaryDirectory() as d:
        with patch.object(app, 'RUNS', Path(d)):
            server = ThreadingHTTPServer(('127.0.0.1', 8765), app.Handler)
            server.manager = Manager(d)
            t = Thread(target=server.serve_forever, daemon=True)
            t.start()
            base = 'http://127.0.0.1:8765'

            def get(path):
                with urllib.request.urlopen(base + path, timeout=5) as r:
                    return r.read()

            def post(path, obj, token):
                req = urllib.request.Request(
                    base + path,
                    data=json.dumps(obj).encode(),
                    headers={'Content-Type': 'application/json', 'Origin': base, 'X-Sentinel-Token': token},
                )
                with urllib.request.urlopen(req, timeout=5) as r:
                    return json.loads(r.read())

            try:
                html = get('/')
                assert b'Repair Safety Passport' in html and b'offlinefile' in html and b'livemodel' in html
                assert b'textContent' in get('/app.js')
                assert get('/style.css')
                assert json.loads(get('/health'))['status'] == 'ok'
                state = json.loads(get('/api/state'))
                token = state['csrf']
                assert 'live_ai' in state
                print('PASS: HTML, JS, CSS, health and state')

                try:
                    post('/api/start', {'case': 'calculator'}, 'invalid')
                    raise AssertionError('Missing auth accepted')
                except urllib.error.HTTPError as e:
                    assert e.code == 403
                print('PASS: unauthorized POST rejected')

                jid = post('/api/start', {'case': 'calculator'}, token)['job_id']
                for _ in range(150):
                    s = json.loads(get('/api/state'))
                    if not s['running']:
                        break
                    time.sleep(.1)
                report = json.loads(get('/api/passport/' + jid))
                assert report['status'] == 'VERIFIED_CANDIDATE'
                print('PASS: job creation, state and passport export')

                post('/api/stop', {}, token)
                assert json.loads(get('/api/state'))['halted']
                post('/api/reset', {}, token)
                assert not json.loads(get('/api/state'))['halted']
                print('PASS: stop and reset')

                post('/api/preferences', {'history_limit': 12, 'memory_limit': 4}, token)
                assert json.loads(get('/api/state'))['settings']['history_limit'] == 12
                try:
                    post('/api/preferences', {'history_limit': 0, 'memory_limit': 4}, token)
                    raise AssertionError('Invalid setting accepted')
                except urllib.error.HTTPError as e:
                    assert e.code == 400
                print('PASS: persistent settings and invalid input rejection')

                try:
                    post('/api/review-memory', {'run_key': jid, 'patch_hash': report['patch_hash'], 'confirmation': 'SAVE REVIEW'}, token)
                    raise AssertionError('Non-Docker review accepted')
                except urllib.error.HTTPError as e:
                    assert e.code == 400
                print('PASS: non-Docker review reference rejected')

                try:
                    post('/api/live-model', {'case': 'calculator', 'confirmed': True}, token)
                    raise AssertionError('Disabled live model accepted')
                except urllib.error.HTTPError as e:
                    assert e.code == 400
                print('PASS: gated live-model endpoint rejected when disabled')
            finally:
                server.shutdown()
                server.server_close()
                t.join()


if __name__ == '__main__':
    main()
