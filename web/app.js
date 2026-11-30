'use strict';

const $ = id => document.getElementById(id);
let token = '', selected = null, state = null, lastKey = null;
const isOfflineFile = window.location.protocol === 'file:';

function el(tag, text, cls) {
  const e = document.createElement(tag);
  e.textContent = String(text);
  if (cls) e.className = cls;
  return e;
}

function set(id, value) {
  const node = $(id);
  if (node) node.textContent = value;
}

function color(s) {
  return ['VERIFIED_CANDIDATE', 'PASS', 'RUNNING', 'RESOLVED', 'SUCCESS'].includes(s)
    ? 'ok'
    : (['BLOCKED', 'HALTED', 'REJECTED'].includes(s) ? 'bad' : 'warn');
}

function metric(label, value) {
  const d = el('div', '', 'metric');
  d.append(el('small', label), el('strong', value));
  return d;
}

let prefsLoaded = false;

function renderDetails(s) {
  if (!prefsLoaded) {
    $('historylimit').value = s.settings.history_limit;
    $('memorylimit').value = s.settings.memory_limit;
    prefsLoaded = true;
  }
  $('saveprefs').disabled = s.running || isOfflineFile;
  $('reviewmemory').replaceChildren();
  for (const r of s.reviewed_repairs || []) {
    const d = el('div', '', 'factor');
    const same = s.reports.some(
      x => x.audit_valid && x.patch_hash === r.patch_hash && x.run_key !== r.run_key && x.mode === r.mode && (x.ci_event_record?.repository || 'LOCAL_FIXTURE') === r.repository
    );
    d.append(
      el('span', r.diagnosis + ' · ' + r.repository + ' · ' + r.patch_hash.slice(0, 12)),
      el('b', same ? 'Matching verified reference' : 'Historical reference')
    );
    $('reviewmemory').append(d);
  }
  if (!$('reviewmemory').children.length) $('reviewmemory').append(el('p', 'No explicitly reviewed references.'));

  $('lifecycle').replaceChildren();
  for (const job of s.job_lifecycle || []) {
    const d = el('div', '', 'factor');
    d.append(el('span', job.id.slice(0, 12) + ' · ' + (job.outcome || 'In progress')), el('b', job.status));
    $('lifecycle').append(d);
  }
  if (!$('lifecycle').children.length) $('lifecycle').append(el('p', 'No persisted jobs yet.'));

  $('sharedbudget').replaceChildren();
  for (const [k, v] of Object.entries(s.shared_budget || {})) {
    const d = el('div', '');
    d.append(el('small', k.replaceAll('_', ' ')), el('div', v));
    $('sharedbudget').append(d);
  }

  $('analytics').replaceChildren();
  for (const [mode, a] of Object.entries(s.analytics || {})) {
    const section = el('div', '', 'factor');
    const detail = el('div', '');
    detail.append(
      el('b', mode),
      el('p', `${a.verified}/${a.jobs} verified · ${a.blocked} blocked · ${a.other} other · mean ${a.mean_seconds ?? '—'} s · median ${a.median_seconds ?? '—'} s`),
      el('p', `Estimated cost: $${a.estimated_cost_usd} (${a.cost_records} records) · attempts: ${JSON.stringify(a.attempts)}`)
    );
    section.append(detail);
    $('analytics').append(section);
  }
  if (!$('analytics').children.length) $('analytics').append(el('p', 'No recorded jobs.'));

  $('settings').replaceChildren();
  for (const [k, v] of Object.entries(s.settings || {})) {
    const d = el('div', '');
    d.append(el('small', k.replaceAll('_', ' ')), el('div', v));
    $('settings').append(d);
  }
}

$('theme').onclick = () => {
  const root = document.documentElement;
  const light = root.dataset.theme ? root.dataset.theme === 'light' : matchMedia('(prefers-color-scheme: light)').matches;
  root.dataset.theme = light ? 'dark' : 'light';
  $('theme').textContent = light ? 'Light theme' : 'Dark theme';
};

function renderPassport(r) {
  if (!r) {
    $('passport').textContent = 'Select a completed job to inspect its evidence.';
    set('baseline', '—');
    set('verification', '—');
    set('diff', '—');
    return;
  }
  const p = $('passport');
  p.replaceChildren();
  const top = el('div', '', 'passport-grid');
  [
    ['Outcome', r.status],
    ['Evidence coverage', (r.readiness ?? 0) + '% (not a safety probability)'],
    ['Mode', r.mode || 'UNKNOWN'],
    ['Runner', r.sandbox || 'unknown'],
    ['Review requirement', r.review?.level || 'STANDARD'],
    ['Review reason', r.review?.reason || 'Offline inspection'],
    ['CI run', r.ci_event_record?.run_id || 'Not linked'],
    ['Recorded PR', r.publication_record?.url || 'Not published'],
    ['Audit verification', r.audit_valid ? 'Valid' : 'Invalid / unverified'],
    ['Estimated model cost', '$' + (r.estimated_cost_usd ?? '0')],
    ['Usage-priced requests', r.cost_accounting?.usage_priced_requests ?? 'Not recorded'],
    ['Reservation-estimated requests', r.cost_accounting?.reservation_estimated_requests ?? 'Not recorded'],
    ['Recorded publication approval', r.publication_record?.approval || r.approval || 'NOT_APPROVED'],
    ['Patch SHA-256', r.patch_hash || 'None'],
    ['Unique candidates', r.unique_candidates ?? 1],
    ['Independent challenge', r.independent_challenges_required
      ? (r.independent_challenges?.length
        ? r.independent_challenges.map(c => `#${c.attempt}: ${c.result?.status || 'UNKNOWN'}`).join(' -> ')
        : 'Required (not reached)')
      : 'Not required'],
    ['Retry feedback', r.retry_feedback?.length
      ? r.retry_feedback.map(f => `#${f.attempt}: ${f.outcome}`).join(' · ')
      : 'None (resolved on first valid candidate)'],
    ['Reason', r.reason || 'None'],
    ['Diagnosis', r.diagnosis || 'None'],
    ['Publication', r.publication_record ? 'Recorded publication: ' + (r.publication_record.status || 'historical record') : (r.publication || 'SHADOW_ONLY')],
  ].forEach(([k, v]) => {
    const d = el('div', '');
    d.append(el('small', k), el('div', v));
    top.append(d);
  });
  p.append(top);
  Object.entries(r.readiness_factors || {}).forEach(([k, v]) => {
    const d = el('div', '', 'factor');
    d.append(el('span', k), el('b', v ? 'PASS' : 'NOT ESTABLISHED', v ? 'ok' : 'warn'));
    p.append(d);
  });
  set('baseline', r.baseline?.output || 'Not executed');
  set('verification', r.verification?.output || 'Not executed');
  set('diff', r.diff || 'No verified candidate');
}

function render(s) {
  renderDetails(s);
  state = s;
  token = s.csrf;
  if (s.latest_key && s.latest_key !== lastKey) {
    selected = s.latest_key;
    lastKey = s.latest_key;
  }
  set('integration', 'Docker: ' + (s.docker_status || (s.docker_cli ? 'present (engine not checked)' : 'not found')) + ' · GitHub CI: ' + (s.ci_configured ? s.remote : 'not configured'));
  $('ci').disabled = $('watch').disabled = s.running || s.halted || !s.ci_configured || isOfflineFile;
  set('message', s.message);

  $('incidents').replaceChildren();
  (s.incidents || []).forEach(x => {
    const d = el('div', '', 'factor');
    d.append(el('span', x.diagnosis), el('b', x.count + ' total · ' + x.docker_count + ' Docker · ' + x.ci_count + ' CI'));
    $('incidents').append(d);
  });
  if (!s.incidents?.length) $('incidents').append(el('p', 'No verified diagnoses yet.'));

  set('status', isOfflineFile ? 'OFFLINE VIEWER' : (s.halted ? 'STOPPED' : s.running ? 'RUNNING' : 'READY'));
  set('running', s.running ? 'Job in progress' : 'Idle');
  $('start').disabled = s.running || s.halted || isOfflineFile;
  $('model').disabled = s.running || s.halted || !s.local_model || isOfflineFile;
  set('modelstatus', s.local_model ? 'Configured local model: ' + s.local_model + ' (no cloud fallback)' : 'Local model not configured; fixture mode available');

  const liveReady = Boolean(s.live_ai?.ready && Number(s.shared_budget?.limit_usd || 0) > 0);
  if ($('cilive')) $('cilive').disabled = s.running || s.halted || !s.ci_full_configured || !liveReady || isOfflineFile;
  $('livemodel').disabled = s.running || s.halted || !liveReady || isOfflineFile;
  set('livemodelstatus', liveReady ? `Live AI ready: ${s.live_ai.provider} / ${s.live_ai.model}` : 'Live AI disabled (set SENTINEL_ENABLE_LIVE_AI=1 + positive SENTINEL_APP_BUDGET)');

  $('block').disabled = s.running || s.halted || isOfflineFile;
  $('reset').disabled = s.running || !s.halted || isOfflineFile;
  $('stop').disabled = isOfflineFile;

  if (!$('case').options.length) {
    (s.cases || []).forEach(c => $('case').append(el('option', c)));
  }

  const reports = s.reports || [];
  const verified = reports.filter(r => r.status === 'VERIFIED_CANDIDATE' && r.audit_valid === true);
  const blocked = reports.filter(r => r.status === 'BLOCKED' && r.audit_valid === true);
  $('metrics').replaceChildren(
    metric('Completed jobs', reports.length),
    metric('Verified candidates', verified.length),
    metric('Quarantined / blocked', blocked.length),
    metric('Mean runtime', reports.length ? (reports.reduce((a, r) => a + (r.seconds || 0), 0) / reports.length).toFixed(2) + ' s' : '—')
  );

  $('timeline').replaceChildren();
  if (!s.events?.length) $('timeline').append(el('p', 'No active job.'));
  (s.events || []).forEach(e => {
    const d = el('div', '');
    d.append(el('span', (e.sequence ?? '-') + ' · ' + e.event_type), el('b', e.status, color(e.status)));
    $('timeline').append(d);
  });

  $('history').replaceChildren();
  if (!reports.length) $('history').append(el('p', 'No completed jobs.'));
  if (!selected && reports.length) selected = reports[0].run_key;
  reports.forEach(r => {
    const b = el('button', '', 'job');
    b.type = 'button';
    const modeTag = r.mode === 'LIVE_AI' ? 'LIVE_AI' : (r.mode === 'LOCAL_MODEL' ? 'LOCAL_AI' : 'FIXTURE');
    const lastCh = r.independent_challenges?.length ? ' · ch:' + r.independent_challenges[r.independent_challenges.length - 1]?.result?.status : '';
    b.append(el('span', r.run_key.slice(0, 16) + ' · ' + modeTag + ' · ' + (r.sandbox || 'local') + lastCh + ' · ' + (r.seconds ?? 0) + 's', r.run_key === selected ? 'selected' : ''), el('b', r.status, color(r.status)));
    b.onclick = () => { selected = r.run_key; render(s); };
    $('history').append(b);
  });

  const r = reports.find(item => item.run_key === selected);
  $('download').disabled = !r || isOfflineFile;
  $('remember').disabled = !r || r.sandbox !== 'docker' || r.review?.level === 'BLOCKED' || s.running || s.halted || isOfflineFile;
  $('publish').disabled = !r?.publish_eligible || s.running || s.halted || isOfflineFile;
  set('publishstatus', r?.publication_record?.status || (r?.publish_eligible ? 'Eligible: fresh Docker verification required before draft creation.' : 'Not eligible for draft publication.'));
  renderPassport(r);
}

$('offlinefile').addEventListener('change', event => {
  const file = event.target.files?.[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = e => {
    const text = String(e.target?.result || '').trim();
    try {
      if (file.name.endsWith('.json')) {
        const obj = JSON.parse(text);
        const r = { ...obj, run_key: obj.job_id || file.name };
        render({
          running: false, halted: false, events: r.events || [], reports: [r], cases: [],
          message: 'Loaded offline passport: ' + file.name, docker_cli: false, ci_configured: false,
          incidents: [], reviewed_repairs: [], job_lifecycle: [], shared_budget: {}, analytics: {},
          settings: { history_limit: 100, memory_limit: 25, deployment: 'Offline file viewer' }, csrf: '',
        });
        set('offlinestatus', 'Loaded passport JSON: ' + file.name);
      } else {
        const events = text.split('\n').filter(Boolean).map(line => JSON.parse(line));
        render({
          running: false, halted: false, events, reports: [], cases: [],
          message: 'Loaded JSONL ledger: ' + file.name, docker_cli: false, ci_configured: false,
          incidents: [], reviewed_repairs: [], job_lifecycle: [], shared_budget: {}, analytics: {},
          settings: { history_limit: 100, memory_limit: 25, deployment: 'Offline file viewer' }, csrf: '',
        });
        set('offlinestatus', `Loaded ${events.length} audit events from ${file.name}`);
      }
    } catch {
      set('offlinestatus', 'Could not parse selected file as valid JSON or JSONL.');
    }
  };
  reader.readAsText(file);
});

async function refresh() {
  if (isOfflineFile) return;
  try {
    const r = await fetch('/api/state', { cache: 'no-store' });
    if (!r.ok) throw Error('Dashboard unavailable');
    render(await r.json());
  } catch (e) {
    set('message', e.message);
  }
}

async function action(path, body) {
  try {
    const r = await fetch('/api/' + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Sentinel-Token': token },
      body: JSON.stringify(body),
    });
    const obj = await r.json();
    if (!r.ok) throw Error(obj.error);
    if (obj.job_id && (path === 'start' || path === 'live-model')) selected = obj.job_id;
    set(
      'message',
      path === 'start' || path === 'ci' || path === 'model' || path === 'live-model' || path === 'publish'
        ? 'Job submitted'
        : path === 'stop' ? 'Stop requested' : path === 'reset' ? 'Stop reset' : 'Local settings/review saved'
    );
    await refresh();
  } catch (e) {
    set('message', e.message);
  }
}

$('model').onclick = () => {
  if (confirm('Run the configured installed local-only model on the selected demo fixture in Docker?')) {
    action('model', { case: $('case').value, confirmed: true });
  }
};
$('livemodel').onclick = () => {
  if (confirm('Run the configured live AI provider on the selected demo fixture in Docker? Estimated cost counts against shared budget.')) {
    action('live-model', { case: $('case').value, confirmed: true });
  }
};
$('start').onclick = () => action('start', { case: $('case').value, runner: $('runner').value });
$('block').onclick = () => action('start', { case: $('case').value, hostile: true, runner: $('runner').value });
$('ci').onclick = () => action('ci', { watch: false, live_ai: $('cilive')?.checked === true });
$('watch').onclick = () => action('ci', { watch: true, live_ai: $('cilive')?.checked === true });
$('stop').onclick = () => { if (confirm('Stop active work and block new jobs?')) action('stop', {}); };
$('reset').onclick = () => action('reset', {});
$('download').onclick = () => {
  if (!selected) return;
  const a = document.createElement('a');
  a.href = '/api/passport/' + selected;
  a.download = 'sentinel-passport-' + selected + '.json';
  a.click();
};

$('publish').onclick = () => {
  const r = state?.reports.find(item => item.run_key === selected);
  if (!r?.publish_eligible) return;
  const approval = prompt(
    'Review the displayed diff first. Create a NEW draft PR in ' + state.remote + ' at ' + r.ci_event_record.commit +
    '? This writes a branch and PR and may trigger Actions. Type PUBLISH DRAFT to approve.'
  );
  if (approval === 'PUBLISH DRAFT') {
    action('publish', { run_key: r.run_key, confirmation: approval, patch_hash: r.patch_hash });
  }
};

$('remember').onclick = () => {
  const r = state?.reports.find(item => item.run_key === selected);
  if (r && confirm('Save this as a local reviewed reference only? This does not approve publication or apply a patch.')) {
    action('review-memory', { run_key: r.run_key, patch_hash: r.patch_hash, confirmation: 'SAVE REVIEW' });
  }
};

$('saveprefs').onclick = async () => {
  if (!confirm('Save settings? Reducing the memory limit removes older local review references.')) return;
  await action('preferences', { history_limit: Number($('historylimit').value), memory_limit: Number($('memorylimit').value) });
  set('prefstatus', $('message').textContent);
};

if (isOfflineFile) {
  render({
    running: false, halted: false, events: [], reports: [], cases: [],
    message: 'Offline file mode active: load a passport.json or audit.jsonl file above, or run python app.py.',
    docker_cli: false, ci_configured: false, incidents: [], reviewed_repairs: [],
    job_lifecycle: [], shared_budget: {}, analytics: {},
    settings: { history_limit: 100, memory_limit: 25, deployment: 'Offline file viewer' }, csrf: '',
  });
} else {
  refresh();
  setInterval(refresh, 800);
}
