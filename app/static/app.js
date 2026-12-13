const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
const state = { config: null, history: [], currentOutput: '', profile: 'balanced' };
const sidebar = $('#sidebar');
const input = $('#source-text');
const analyzeButton = $('#analyze-button');
const clearButton = $('#clear-button');
const copyButton = $('#copy-button');
const resultPanel = $('#result-panel');
const resultContent = $('#result-content');
const resultFooter = $('#result-footer');
const analysisDetails = $('#analysis-details');
const detectionList = $('#detection-list');
const thresholdList = $('#threshold-list');
const message = $('#message');

async function request(path, options) {
  const response = await fetch(path, options);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || `Request failed (${response.status})`);
  return payload;
}

function notify(text, isError = false) {
  const toast = $('#toast');
  toast.textContent = text;
  toast.classList.toggle('error', isError);
  toast.hidden = false;
  window.clearTimeout(notify.timer);
  notify.timer = window.setTimeout(() => { toast.hidden = true; }, 3200);
}

function showMessage(text) {
  message.textContent = text;
  message.hidden = false;
}

function activatePage(name, updateHash = true) {
  const page = $(`#page-${name}`);
  if (!page) name = 'overview';
  $$('.page').forEach((item) => item.classList.toggle('active', item.id === `page-${name}`));
  $$('.nav-item').forEach((item) => {
    const active = item.dataset.page === name;
    item.classList.toggle('active', active);
    if (active) item.setAttribute('aria-current', 'page');
    else item.removeAttribute('aria-current');
  });
  $('#current-section').textContent = $(`#page-${name}`).dataset.title;
  if (updateHash && location.hash !== `#${name}`) history.replaceState(null, '', `#${name}`);
  sidebar.classList.remove('open');
  if (name === 'history') loadHistory();
}

$$('.nav-item').forEach((button) => button.addEventListener('click', () => activatePage(button.dataset.page)));
$$('[data-go]').forEach((button) => button.addEventListener('click', () => activatePage(button.dataset.go)));
$('#mobile-menu').addEventListener('click', () => sidebar.classList.toggle('open'));
document.addEventListener('click', (event) => {
  if (sidebar.classList.contains('open') && !sidebar.contains(event.target) && !$('#mobile-menu').contains(event.target)) {
    sidebar.classList.remove('open');
  }
});
window.addEventListener('hashchange', () => activatePage(location.hash.slice(1), false));

function updateCounter() {
  const max = state.config?.max_input_chars || 20000;
  input.maxLength = max;
  $('#char-count').textContent = `${input.value.length.toLocaleString()} / ${max.toLocaleString()}`;
}

function friendlyModelNames(models = []) {
  return models.map((model) => {
    const lower = model.toLowerCase();
    if (lower.includes('deberta')) return 'DeBERTaV3';
    if (lower.includes('roberta')) return 'RoBERTa';
    return model;
  });
}

function sourceLabel(source) {
  if (source === 'regex') return 'Regex';
  if (source === 'ensemble') return 'Ensemble';
  return 'Fused';
}

function renderDetections(detections = []) {
  detectionList.replaceChildren();
  if (!detections.length) {
    const empty = document.createElement('p');
    empty.className = 'no-detections';
    empty.textContent = 'No spans met the configured detection checks. Detection may miss some personal information.';
    detectionList.append(empty);
    return;
  }
  for (const detection of detections) {
    const row = document.createElement('div');
    row.className = 'detection-item';
    const left = document.createElement('div');
    left.className = 'detection-main';
    const icon = document.createElement('span');
    icon.className = 'entity-icon';
    icon.textContent = detection.entity_type.slice(0, 2);
    const label = document.createElement('span');
    label.className = 'entity-name';
    label.textContent = detection.entity_type.replaceAll('_', ' ');
    left.append(icon, label);
    const meta = document.createElement('span');
    meta.className = 'entity-meta';
    const confidence = Math.round(detection.confidence * 100);
    meta.textContent = `${sourceLabel(detection.source)} · ${confidence}%`;
    row.append(left, meta);
    detectionList.append(row);
  }
}

function renderThresholdChips(thresholds = {}) {
  thresholdList.replaceChildren();
  for (const [category, threshold] of Object.entries(thresholds).sort(([a], [b]) => a.localeCompare(b))) {
    const chip = document.createElement('span');
    chip.className = 'threshold-chip';
    const label = document.createElement('b');
    label.textContent = category.replaceAll('_', ' ');
    chip.append(label, document.createTextNode(` ${Math.round(threshold * 100)}%`));
    thresholdList.append(chip);
  }
}

function displayAnalysis(data, isHistorical = false) {
  state.currentOutput = data.redacted_text;
  state.profile = data.sensitivity_profile || 'balanced';
  updateProfileControls();
  resultContent.textContent = data.redacted_text;
  resultFooter.hidden = false;
  analysisDetails.hidden = false;
  copyButton.disabled = false;
  renderDetections(data.detections || []);
  const count = data.detection_count ?? data.detections?.length ?? 0;
  $('#detection-summary').textContent = `${count} ${count === 1 ? 'span' : 'spans'} redacted`;
  $('#output-subtitle').textContent = isHistorical ? `Saved analysis · ${formatDate(data.created_at)}` : 'Sanitized result is ready to review';
  $('#model-caption').textContent = friendlyModelNames(data.models).join(' + ') || 'Configured model ensemble';
  $('#profile-caption').textContent = profileLabels[state.profile] || 'Balanced';
  renderThresholdChips(data.risk_thresholds || {});
}

function formatDate(isoDate) {
  if (!isoDate) return 'Date unavailable';
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(isoDate));
}

function activeThresholds() {
  const base = state.config?.risk_thresholds || {};
  const adjustment = state.config?.sensitivity_profiles?.[state.profile] || 0;
  return Object.fromEntries(Object.entries(base).map(([category, value]) => [
    category, Math.round(Math.min(0.99, Math.max(0.05, value + adjustment)) * 100) / 100,
  ]));
}

const profileLabels = { balanced: 'Balanced', sensitive: 'More sensitive', selective: 'More selective' };
const profileDescriptions = {
  balanced: 'Uses the configured category thresholds. Regex checks are unchanged.',
  sensitive: 'Lowers model cutoffs by 15 points. This may flag more text, including more false positives. Regex checks are unchanged.',
  selective: 'Raises model cutoffs by 10 points. This may return fewer model spans. Regex checks are unchanged.',
};

function updateProfileControls() {
  $$('[data-profile]').forEach((button) => {
    const selected = button.dataset.profile === state.profile;
    button.classList.toggle('selected', selected);
    button.setAttribute('aria-pressed', String(selected));
  });
  const description = $('#profile-description');
  if (description) description.textContent = profileDescriptions[state.profile] || profileDescriptions.balanced;
}

function selectProfile(profile) {
  if (!state.config?.sensitivity_profiles || !(profile in state.config.sensitivity_profiles)) return;
  state.profile = profile;
  updateProfileControls();
  renderThresholdCards();
}

$$('[data-profile]').forEach((button) => button.addEventListener('click', () => selectProfile(button.dataset.profile)));

function renderThresholdCards() {
  const thresholds = activeThresholds();
  const grid = $('#threshold-grid');
  grid.replaceChildren();
  const entries = Object.entries(thresholds).sort((a, b) => a[1] - b[1]);
  $('#threshold-total').textContent = entries.length.toString().padStart(2, '0');
  $('#stat-categories').textContent = entries.length.toString().padStart(2, '0');
  for (const [category, value] of entries) {
    const card = document.createElement('article');
    card.className = 'threshold-card';
    const head = document.createElement('div');
    head.className = 'threshold-card-top';
    const name = document.createElement('b');
    name.textContent = category.replaceAll('_', ' ');
    const risk = document.createElement('span');
    risk.textContent = ['SSN', 'CREDIT_CARD'].includes(category) ? 'HIGHER RISK'
      : ['EMAIL', 'PHONE'].includes(category) ? 'STRUCTURED PII' : 'CONTEXTUAL';
    head.append(name, risk);
    const description = document.createElement('p');
    description.textContent = `Model predictions must meet this cutoff in the ${profileLabels[state.profile].toLowerCase()} profile.`;
    const track = document.createElement('div');
    track.className = 'threshold-track';
    const fill = document.createElement('div');
    fill.className = 'threshold-fill';
    fill.style.width = `${Math.max(0, Math.min(100, value * 100))}%`;
    track.append(fill);
    const foot = document.createElement('div');
    foot.className = 'threshold-card-foot';
    const low = document.createElement('span');
    low.textContent = 'More sensitive';
    const displayValue = document.createElement('b');
    displayValue.textContent = `${Math.round(value * 100)}% cutoff`;
    const high = document.createElement('span');
    high.textContent = 'More selective';
    foot.append(low, displayValue, high);
    card.append(head, description, track, foot);
    grid.append(card);
  }
  if (!entries.length) grid.innerHTML = '<div class="loading-card">Risk thresholds could not be loaded.</div>';
}

function updateModelSection(models = []) {
  const ids = models || [];
  const deberta = ids.find((id) => id.toLowerCase().includes('deberta'));
  const roberta = ids.find((id) => id.toLowerCase().includes('roberta'));
  $('#deberta-id').textContent = deberta || 'Not configured';
  $('#roberta-id').textContent = roberta || 'Not configured';
}

function renderHistoryRow(item, compact = false) {
  const button = document.createElement('button');
  button.className = compact ? 'recent-row' : 'history-card';
  button.type = 'button';
  button.dataset.analysisId = item.analysis_id;
  const icon = document.createElement('span');
  icon.className = compact ? 'recent-file' : 'history-card-icon';
  icon.textContent = '▤';
  const info = document.createElement('span');
  info.className = compact ? 'recent-info' : 'history-card-info';
  const title = document.createElement('b');
  title.textContent = `${item.detection_count} ${item.detection_count === 1 ? 'span' : 'spans'} redacted`;
  const sub = document.createElement('small');
  sub.textContent = `${formatDate(item.created_at)} · ${item.input_length.toLocaleString()} characters`;
  info.append(title, sub);
  button.append(icon, info);
  if (compact) {
    const count = document.createElement('span');
    count.className = 'recent-count';
    count.textContent = `${item.input_length} chars`;
    button.append(count);
  } else {
    const tags = document.createElement('span');
    tags.className = 'history-tags';
    const label = document.createElement('span');
    label.textContent = 'REDACTED';
    const models = document.createElement('span');
    models.textContent = profileLabels[item.sensitivity_profile] || 'Balanced';
    tags.append(label, models);
    const open = document.createElement('span');
    open.className = 'history-open';
    open.textContent = 'View result →';
    button.append(tags, open);
  }
  return button;
}

async function loadHistory(limit = 20) {
  const list = $('#history-list');
  const overview = $('#overview-history');
  try {
    const data = await request(`/v1/analyses?limit=${limit}`);
    state.history = data.items || [];
    $('#stat-analyses').textContent = data.total_count.toLocaleString();
    $('#history-badge').textContent = data.total_count > 99 ? '99+' : data.total_count.toString();
    $('#history-total').textContent = `${data.total_count.toLocaleString()} saved ${data.total_count === 1 ? 'analysis' : 'analyses'}`;
    overview.replaceChildren();
    list.replaceChildren();
    if (!state.history.length) {
      overview.innerHTML = '<div class="empty-row">No analyses yet. Run your first text check.</div>';
      list.innerHTML = '<div class="surface empty-row">No saved analyses yet. Your sanitized results will appear here.</div>';
    } else {
      state.history.slice(0, 4).forEach((item) => overview.append(renderHistoryRow(item, true)));
      state.history.forEach((item) => list.append(renderHistoryRow(item, false)));
      if (data.total_count > state.history.length) {
        const note = document.createElement('div');
        note.className = 'loading-row';
        note.textContent = `Showing the latest ${state.history.length} of ${data.total_count} analyses.`;
        list.append(note);
      }
    }
    $$('.recent-row,.history-card').forEach((row) => row.addEventListener('click', () => openSavedAnalysis(row.dataset.analysisId)));
  } catch (error) {
    $('#history-total').textContent = 'Could not load saved analyses';
    overview.innerHTML = '<div class="empty-row">Analysis history is unavailable.</div>';
    list.innerHTML = '<div class="surface empty-row">Could not connect to the analysis database.</div>';
    $('#stat-analyses').textContent = '—';
  }
}

async function openSavedAnalysis(id) {
  try {
    const record = await request(`/v1/analyses/${encodeURIComponent(id)}`);
    activatePage('analyze');
    displayAnalysis(record, true);
    $('#output-subtitle').textContent = `Saved analysis · ${formatDate(record.created_at)}`;
  } catch (error) {
    notify(error.message, true);
  }
}

async function loadConfig() {
  try {
    state.config = await request('/v1/config');
    updateCounter();
    updateModelSection(state.config.models);
    renderThresholdCards();
  } catch (error) {
    $('#system-status-text').textContent = 'API unavailable';
    renderThresholdCards();
    notify('Could not load project configuration from the API.', true);
  }
}

async function checkHealth() {
  try {
    const data = await request('/health');
    $('#system-status-text').textContent = data.database === 'ready' ? 'System ready' : 'Database unavailable';
    $('#stat-database').textContent = data.database === 'ready' ? 'Ready' : 'Offline';
  } catch {
    $('#system-status-text').textContent = 'API unavailable';
    $('#stat-database').textContent = 'Offline';
  }
}

input.addEventListener('input', updateCounter);
$('#clear-button').addEventListener('click', () => {
  input.value = '';
  updateCounter();
  message.hidden = true;
  state.currentOutput = '';
  resultContent.innerHTML = '<div class="output-empty"><span>✳</span><p>Ready when you are</p><small>Run an analysis to view the sanitized result</small></div>';
  resultFooter.hidden = true;
  analysisDetails.hidden = true;
  copyButton.disabled = true;
  input.focus();
});

$('#load-example').addEventListener('click', () => {
  input.value = 'Please contact Alex Morgan at alex.morgan@example.com or call (212) 555-0199 about account 4111 1111 1111 1111.';
  updateCounter();
  input.focus();
  notify('Example text loaded. Select Analyze text when you are ready.');
});

copyButton.addEventListener('click', async () => {
  if (!state.currentOutput) return;
  try {
    await navigator.clipboard.writeText(state.currentOutput);
    copyButton.textContent = 'Copied';
    window.setTimeout(() => { copyButton.textContent = 'Copy'; }, 1400);
  } catch {
    notify('Clipboard access was unavailable. Select the redacted result to copy it.', true);
  }
});

analyzeButton.addEventListener('click', async () => {
  const text = input.value.trim();
  message.hidden = true;
  if (!text) {
    showMessage('Enter some text first.');
    input.focus();
    return;
  }
  analyzeButton.disabled = true;
  resultPanel.setAttribute('aria-busy', 'true');
  analysisDetails.hidden = true;
  analyzeButton.querySelector('.button-label').textContent = 'Analyzing…';
  try {
    const data = await request('/v1/analyze', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, redaction_token: null, sensitivity_profile: state.profile }),
    });
    displayAnalysis(data);
    activatePage('analyze');
    await loadHistory();
  } catch (error) {
    showMessage(`${error.message}. Check that the API and database are running, then try again.`);
  } finally {
    analyzeButton.disabled = false;
    resultPanel.setAttribute('aria-busy', 'false');
    analyzeButton.querySelector('.button-label').textContent = 'Analyze text';
  }
});

input.addEventListener('keydown', (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') analyzeButton.click();
});
$('#refresh-history').addEventListener('click', async () => {
  await loadHistory();
  notify('Analysis history refreshed.');
});

const initialPage = location.hash.slice(1) || 'overview';
activatePage(initialPage, !location.hash);
updateCounter();
loadConfig();
checkHealth();
loadHistory();
