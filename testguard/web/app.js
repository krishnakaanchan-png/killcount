const find = (selector) => document.querySelector(selector);
const state = { runs: [], current: null, data: null, sources: null, token: '', view: 'evidence', reviewId: '', reviewStarted: 0, busy: false };
const title = (text = '') => text.replaceAll('_', ' ').replace(/^./, (letter) => letter.toUpperCase());
const element = (tag, text, className) => { const node = document.createElement(tag); if (text !== undefined) node.textContent = text; if (className) node.className = className; return node; };
const icon = (name) => { const image = element('img'); image.src = `/static/icons/${name}_24_regular.svg`; image.alt = ''; return image; };

async function request(path, options = {}) {
  const response = await fetch(path, { ...options, headers: { 'Content-Type': 'application/json', 'X-TestGuard-Token': state.token, ...options.headers } });
  if (!response.ok) { let message = `${response.status} ${response.statusText}`; try { const data = await response.json(); message = typeof data.detail === 'string' ? data.detail : 'Check the required fields.'; } catch {} throw new Error(message); }
  return response.json();
}
function notify(message, error = false) { const notice = find('#notice'); notice.textContent = message; notice.className = `notice${error ? ' error' : ''}`; notice.hidden = false; }
function badge(value) { return element('span', title(value), `status ${value}`); }
function openNew() { find('#new-error').textContent = ''; find('#new-dialog').showModal(); }

async function refresh(selectLatest = false) {
  state.runs = await request('/api/runs'); renderRuns();
  if (selectLatest && state.runs.length) await selectRun(state.runs[0].id);
}
function renderRuns() {
  const list = find('#run-list'); list.replaceChildren();
  const query = find('#run-search').value.toLowerCase();
  for (const run of state.runs.filter((item) => `${item.module} ${item.label} ${item.id}`.toLowerCase().includes(query))) {
    const button = element('button', undefined, `run-item${run.id === state.current ? ' selected' : ''}`);
    button.setAttribute('aria-pressed', run.id === state.current ? 'true' : 'false');
    const copy = element('span', undefined, 'run-copy');
    copy.append(element('span', `${run.module}.py`, 'run-name'), element('span', run.label, 'run-label'), element('span', title(run.decision || run.state), `run-state ${run.decision || run.state}`));
    button.append(icon('document'), copy);
    button.addEventListener('click', () => selectRun(run.id).catch((error) => notify(error.message, true))); list.append(button);
  }
  if (!list.children.length) list.append(element('p', 'No matching evaluations', 'muted'));
}
async function selectRun(runId) {
  state.current = runId;
  const [data, sources] = await Promise.all([request(`/api/runs/${runId}`), request(`/api/runs/${runId}/sources`)]);
  if (state.current !== runId) return;
  state.data = data; state.sources = sources;
  find('#empty').hidden = true; find('#evaluation').hidden = false; find('#notice').hidden = true;
  renderRuns(); renderEvaluation(); await showView(state.view);
}
function renderEvaluation() {
  const { metadata, report } = state.data;
  find('#run-label').textContent = metadata.label;
  find('#module-title').textContent = `${metadata.module}.py`;
  find('#breadcrumb-module').textContent = `${metadata.module}.py`;
  find('#run-meta').textContent = `${metadata.id} / ${new Date(metadata.created_at).toLocaleString()} / ${metadata.state === 'final' ? 'Suite locked' : `${metadata.submissions} of ${metadata.budget} submissions`}`;
  const decision = report?.decision || metadata.state;
  find('#decision').className = `status ${decision}`; find('#decision').textContent = title(decision);
  find('#origin').textContent = report?.origin || 'Frozen source. Awaiting the first candidate evaluation.';
  const metrics = find('#metrics'); metrics.replaceChildren();
  const held = report?.faults?.holdout; const visible = report?.faults?.feedback; const changes = report?.approved_change_rejection;
  const dimensions = [
    ['Original suite', report ? (report.valid ? 'Passed' : 'Invalid') : 'Pending', report?.valid ? 'Two independent executions' : 'Clean-suite gate', !report?.valid && !!report],
    ['Held-out detection', held ? `${held.detected} / ${held.total}` : 'Sealed', held ? `${held.inconclusive} inconclusive outcomes` : 'Available after finalization', false],
    ['Approved changes rejected', changes ? `${changes.rejected} / ${changes.assessed}` : 'Pending', changes ? `${changes.unresolved} unresolved contracts` : 'Independent contract check', !!changes?.rejected],
    ['Feedback detection', visible ? `${visible.detected} / ${visible.total}` : 'Pending', visible ? `${visible.inconclusive} inconclusive outcomes` : 'Awaiting a candidate suite', false]
  ];
  for (const [label, value, note, danger] of dimensions) { const metric = element('div', undefined, 'metric'); metric.append(element('div', label, 'metric-label'), element('div', value, `metric-value${danger ? ' danger' : ''}`), element('div', note, 'metric-note')); metrics.append(metric); }
  find('#suite-editor').value = state.sources.candidate; find('#suite-editor').readOnly = metadata.state !== 'open';
  find('#submit').disabled = metadata.state !== 'open' || metadata.submissions >= metadata.budget;
  find('#finalize').disabled = metadata.state !== 'open'; find('#export').disabled = !report;
  find('#original-source').textContent = state.sources.original;
  find('#suite-diff').textContent = state.sources.diff || 'No changes from the initial suite.';
  renderContracts(); renderFaults(); renderProvenance();
}
function renderContracts() {
  const container = find('#contracts'); container.replaceChildren();
  const findings = state.data.report?.variants || [];
  find('#contract-count').textContent = `${findings.length} checks`;
  if (!findings.length) container.append(element('p', 'No contract evidence has been evaluated for this run.', 'muted'));
  for (const finding of findings) {
    const danger = ['bug_preserved', 'refactor_rejected', 'missed_historical_bug'].includes(finding.verdict);
    const row = element('article', undefined, `contract${danger ? ' danger' : finding.verdict === 'unresolved' ? ' pending' : ''}`);
    const top = element('div', undefined, 'contract-top'); top.append(element('h3', title(finding.kind === 'fix' ? 'Accepted fix compatibility' : finding.kind === 'refactor' ? 'Refactor compatibility' : 'Historical regression')), badge(finding.verdict));
    row.append(top, element('p', finding.requirement));
    const proof = element('div', undefined, 'contract-proof');
    for (const [label, execution] of [['Contract on original', finding.contract_original], ['Contract on change', finding.contract_changed], ['Candidate on change', finding.candidate_changed]]) { const entry = element('span', `${label}: `); const outcome = element('strong', execution ? title(execution.status) : 'Not assessed'); outcome.dataset.status = execution?.status || 'pending'; entry.append(outcome); proof.append(entry); }
    row.append(proof);
    const footer = element('div', undefined, 'contract-footer'); const provenance = element('div', `${finding.authority}\n${finding.reviewer || 'Review pending'}`, 'muted');
    const review = element('button', undefined, 'secondary'); review.append(icon('checkmark'), document.createTextNode('Review')); review.addEventListener('click', () => openReview(finding.id, finding.requirement)); footer.append(provenance, review); row.append(footer);
    const evidence = element('details'); evidence.append(element('summary', 'Executable evidence'));
    const reference = state.sources.variants.find((variant) => variant.id === finding.id);
    evidence.append(element('pre', finding.contract_suite || reference?.contract || 'No contract test available.'));
    if (finding.candidate_changed?.output) evidence.append(element('pre', finding.candidate_changed.output));
    row.append(evidence);
    const reviews = state.data.reviews.filter((record) => record.finding_id === finding.id);
    if (reviews.length) { const latest = reviews.at(-1); row.append(element('p', `${title(latest.decision)} by ${latest.reviewer}: ${latest.comment}`, 'muted')); }
    container.append(row);
  }
}
function renderFaults() {
  const body = find('#faults'); body.replaceChildren(); const filter = find('#fault-filter').value;
  const faults = (state.data.report?.mutations || []).filter((fault) => filter === 'all' || fault.verdict === filter || fault.partition === filter);
  for (const fault of faults) {
    const row = element('tr', undefined, 'fault-row'); row.tabIndex = 0; row.setAttribute('aria-expanded', 'false');
    row.append(element('td', `Line ${fault.lineno}`)); const change = element('td'); change.append(element('code', `- ${fault.before}`, 'change-before'), element('code', `+ ${fault.after}`, 'change-after'));
    const partition = element('td', fault.partition === 'holdout' ? 'Held out' : 'Feedback', 'partition'); const outcome = element('td'); outcome.append(badge(fault.verdict)); row.append(change, partition, outcome);
    const detail = element('tr', undefined, 'fault-detail'); detail.hidden = true; const cell = element('td'); cell.colSpan = 4; cell.append(element('pre', fault.execution?.output || 'No executable outcome was available.'));
    const review = element('button', 'Review finding', 'secondary'); review.addEventListener('click', () => openReview(fault.id, `${fault.before} -> ${fault.after}`)); cell.append(review); detail.append(cell);
    const toggle = () => { detail.hidden = !detail.hidden; row.setAttribute('aria-expanded', String(!detail.hidden)); };
    row.addEventListener('click', toggle); row.addEventListener('keydown', (event) => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); toggle(); } }); body.append(row, detail);
  }
  if (!faults.length) { const row = element('tr'); const cell = element('td', 'No fault evidence in this view.', 'muted'); cell.colSpan = 4; row.append(cell); body.append(row); }
}
function renderProvenance() {
  const report = state.data.report; const list = find('#provenance'); list.replaceChildren();
  const values = [['Run', state.current], ['Case SHA-256', state.data.metadata.case_hash], ['Source revision', report?.source_revision || 'Frozen'], ['Source SHA-256', report?.source_hash || 'Pending'], ['Suite SHA-256', report?.suite_hash || 'Pending'], ['Execution', report?.runner?.mode || 'Not evaluated'], ['Sandbox image', report?.runner?.image || 'Not recorded'], ['Policy threshold', report ? `${report.minimum_detection * 100}% minimum detection per partition` : 'Pending'], ['Evidence phase', report?.phase || 'Frozen']];
  for (const [label, value] of values) list.append(element('dt', label), element('dd', value));
  const limitations = find('#limitations'); limitations.replaceChildren(); for (const text of report?.limitations || []) limitations.append(element('li', text));
}
async function showView(view) {
  state.view = view;
  for (const button of document.querySelectorAll('.tab')) { const active = button.dataset.view === view; button.classList.toggle('active', active); button.setAttribute('aria-selected', String(active)); }
  for (const panel of document.querySelectorAll('.view')) panel.hidden = panel.id !== `view-${view}`;
  if (view === 'trace' && state.current) {
    const selected = state.current; const events = await request(`/api/runs/${selected}/events`); if (state.current !== selected) return;
    const container = find('#trace'); container.replaceChildren();
    for (const event of events) { const row = element('article', undefined, 'event'); const time = element('time', new Date(event.at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })); const data = element('div'); data.append(element('h3', title(event.type)), element('p', event.data.decision ? `Decision: ${title(event.data.decision)}` : event.data.suite_hash ? `Suite ${event.data.suite_hash.slice(0, 16)}` : `Evidence hash ${event.hash.slice(0, 16)}`)); const details = element('details'); details.append(element('summary', 'Recorded payload'), element('pre', JSON.stringify(event.data, null, 2))); data.append(details); row.append(time, data); container.append(row); }
  }
}
function openReview(id, text) { if (state.busy) return; state.reviewId = id; state.reviewStarted = performance.now(); find('#review-title').textContent = text; find('#review-comment').value = ''; find('#review-error').textContent = ''; find('#review-dialog').showModal(); }
async function executeSuite(finalize) {
  if (!state.current || state.busy) return;
  find('#notice').hidden = true;
  if (finalize) { const dialog = find('#lock-dialog'); dialog.showModal(); const confirmed = await new Promise((resolve) => dialog.addEventListener('close', () => resolve(dialog.returnValue === 'confirm'), { once: true })); if (!confirmed) return; }
  state.busy = true;
  const runId = state.current;
  document.querySelectorAll('.run-item, #new-run, #empty-new, #refresh, #submit, #finalize').forEach((button) => { button.disabled = true; });
  find('#suite-editor').readOnly = true;
  find('#evaluation').setAttribute('aria-busy', 'true');
  notify(finalize ? 'Suite locked. Running independent final checks...' : 'Running the clean-suite gate and feedback checks...');
  try { await request(`/api/runs/${runId}/${finalize ? 'finalize' : 'submit'}`, { method: 'POST', body: JSON.stringify({ source: find('#suite-editor').value }) }); await refresh(); await selectRun(runId); notify('Execution complete. Evidence has been recorded.'); } catch (error) { notify(error.message, true); } finally { state.busy = false; find('#evaluation').setAttribute('aria-busy', 'false'); document.querySelectorAll('#new-run, #empty-new, #refresh').forEach((button) => { button.disabled = false; }); renderRuns(); if (state.data) renderEvaluation(); }
}

find('#new-run').addEventListener('click', openNew); find('#empty-new').addEventListener('click', openNew);
find('#refresh').addEventListener('click', () => refresh().catch((error) => notify(error.message, true)));
find('#run-search').addEventListener('input', renderRuns); find('#fault-filter').addEventListener('change', renderFaults);
document.querySelectorAll('.close-dialog').forEach((button) => button.addEventListener('click', () => button.closest('dialog').close()));
document.querySelectorAll('.tab').forEach((button) => button.addEventListener('click', () => showView(button.dataset.view).catch((error) => notify(error.message, true))));
find('#input-kind').addEventListener('change', () => { const project = find('#input-kind').value === 'project'; find('#project-fields').hidden = !project; find('#source-fields').hidden = project; find('#project-path').required = project; find('#new-module').required = !project; find('#new-source').required = !project; });
find('#new-form').addEventListener('submit', async (event) => { event.preventDefault(); const button = event.submitter; button.disabled = true; const project = find('#input-kind').value === 'project'; const payload = { budget: Number(find('#budget').value), suite: find('#new-suite').value, ...(project ? { project_path: find('#project-path').value } : { module: find('#new-module').value, source: find('#new-source').value }) }; try { const run = await request('/api/runs', { method: 'POST', body: JSON.stringify(payload) }); find('#new-dialog').close(); await refresh(); await selectRun(run.id); await showView('suite'); } catch (error) { find('#new-error').textContent = error.message; } finally { button.disabled = false; } });
find('#review-form').addEventListener('submit', async (event) => { event.preventDefault(); const button = event.submitter; button.disabled = true; try { await request(`/api/runs/${state.current}/reviews`, { method: 'POST', body: JSON.stringify({ finding_id: state.reviewId, reviewer: find('#reviewer').value, decision: find('#review-decision').value, comment: find('#review-comment').value, review_seconds: Math.round((performance.now() - state.reviewStarted) / 1000) }) }); find('#review-dialog').close(); await selectRun(state.current); notify('Review recorded. Measured evidence is unchanged.'); } catch (error) { find('#review-error').textContent = error.message; } finally { button.disabled = false; } });
find('#submit').addEventListener('click', () => executeSuite(false)); find('#finalize').addEventListener('click', () => executeSuite(true));
find('#export').addEventListener('click', () => { if (state.current) window.location.href = `/api/runs/${state.current}/export?format=${find('#export-format').value}`; });
find('#pilot').addEventListener('click', async () => { try { const summary = await request('/api/pilot'); const values = [['Reviewed findings', summary.reviewed_findings], ['Accepted', summary.accepted], ['Dismissed', summary.dismissed], ['Changes requested', summary.needs_changes], ['Reviewers', summary.reviewers], ['Mean review time', summary.mean_review_seconds === null ? 'Not measured' : `${Math.round(summary.mean_review_seconds)} seconds`]]; const list = find('#pilot-data'); list.replaceChildren(); for (const [key, value] of values) list.append(element('dt', key), element('dd', String(value))); find('#pilot-note').textContent = summary.limitation; find('#pilot-dialog').showModal(); } catch (error) { notify(error.message, true); } });

try { const session = await request('/api/session'); state.token = session.csrf_token; find('#runner-status').textContent = session.runner.isolated ? 'Isolated runner' : 'Trusted local mode'; find('#isolation-status').textContent = session.runner.isolated ? 'Docker / no network' : 'Not isolated'; find('#azure-status').textContent = session.azure.configured ? session.azure.deployment : 'Not configured'; await refresh(true); find('#new-run').disabled = false; find('#empty-new').disabled = false; } catch (error) { notify(error.message, true); }