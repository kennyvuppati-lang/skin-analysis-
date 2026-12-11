'use strict';

// Demonstration page logic. All text from the service is inserted with textContent,
// never as HTML, and nothing is stored in the browser.

const MAX_IMAGES = 2;
const PARAMETER_LABELS = {
  texture: 'Texture',
  acne: 'Acne',
  pigmentation: 'Pigmentation',
  oil_balance: 'Oil balance',
  pores: 'Pores',
  under_eye: 'Under-eye',
};
const LEVEL_LABELS = { good: 'Good', fair: 'Fair', needs_attention: 'Needs attention' };
const WARNING_TEXT = {
  image_blurry: 'A photograph looks blurred. Blur hides texture and pores, so those scores may be too high.',
  no_skin_detected: 'No skin was found in a photograph.',
  multiple_faces: 'More than one face was found. Only the largest face was scored.',
  face_too_small: 'The face is small in the photograph. Move closer for more reliable scores.',
};

const fileInput = document.getElementById('files');
const previews = document.getElementById('previews');
const runButton = document.getElementById('run');
const statusLine = document.getElementById('status');
const results = document.getElementById('results');
const apiKeyInput = document.getElementById('apiKey');

/** Creates an element with optional class and text. */
function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function setStatus(message, isError = false) {
  statusLine.textContent = message;
  statusLine.className = isError ? 'status error' : 'status';
}

function selectedFiles() {
  return Array.from(fileInput.files).slice(0, MAX_IMAGES);
}

function readAsDataUrl(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(new Error('The photograph could not be read.'));
    reader.readAsDataURL(file);
  });
}

async function callService(path, images) {
  const headers = { 'Content-Type': 'application/json' };
  const apiKey = apiKeyInput.value.trim();
  if (apiKey) headers['X-API-Key'] = apiKey;

  const response = await fetch(path, { method: 'POST', headers, body: JSON.stringify({ images }) });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const message = body.error && body.error.message ? body.error.message : `Request failed (${response.status}).`;
    throw new Error(message);
  }
  return body;
}

// ---------------------------------------------------------------- rendering

function renderParameters(data) {
  results.append(element('h2', '', 'Skin parameters'));

  if (data.overall_score === null) {
    results.append(element('p', 'warning', 'No skin was found. Take a new photograph in good light with the face filling the frame.'));
  } else {
    const overall = element('div', 'overall');
    const score = element('div', 'overall-score', data.overall_score);
    score.append(element('small', '', ' / 100'));
    overall.append(score, element('div', '', 'Overall skin score. A higher score means a better appearance.'));
    results.append(overall);
  }

  for (const [name, label] of Object.entries(PARAMETER_LABELS)) {
    const entry = data.parameters[name];
    const row = element('div', 'parameter');
    const head = element('div', 'parameter-head');
    head.append(element('span', 'parameter-name', label));
    if (entry.assessed) {
      head.append(element('span', `parameter-score ${entry.level}`, `${entry.score}%  ${LEVEL_LABELS[entry.level]}`));
    } else {
      head.append(element('span', 'parameter-score', 'Not assessed'));
    }
    row.append(head);

    if (entry.assessed) {
      const bar = element('div', 'bar');
      // Widths come from fixed CSS classes in steps of five, which keeps inline styles out of the page.
      bar.append(element('div', `bar-fill ${entry.level} w${Math.round(entry.score / 5) * 5}`));
      row.append(bar);
    }
    row.append(element('p', '', entry.summary));
    results.append(row);
  }

  const warnings = new Set(data.images.flatMap((image) => image.quality_warnings));
  for (const warning of warnings) {
    results.append(element('p', 'warning', WARNING_TEXT[warning] || warning));
  }
  results.append(element('p', 'disclaimer', data.disclaimer));
}

function renderChips(title, items) {
  results.append(element('h3', '', title));
  if (!items || items.length === 0) {
    results.append(element('p', '', 'None suggested.'));
    return;
  }
  const list = element('ul', 'chips');
  for (const item of items) list.append(element('li', '', item));
  results.append(list);
}

function renderLesion(analysis, prefill) {
  const summary = analysis.metadata.summary;
  results.append(element('h2', '', 'Lesion check'));

  const badge = element('span', `badge ${summary.risk_level}`, `Risk level: ${summary.risk_level}`);
  results.append(badge);
  if (summary.risk_level === 'undetermined') {
    results.append(element('p', 'warning', 'No lesion was found. Take a new close-up photograph with the lesion in the centre.'));
  }
  results.append(element('p', '', summary.narrative));

  const details = element('dl');
  for (const key of ['color', 'shape', 'border', 'texture']) {
    details.append(element('dt', '', key.charAt(0).toUpperCase() + key.slice(1)));
    details.append(element('dd', '', analysis.metadata[key].description));
  }
  results.append(details);

  renderChips('Features of note', summary.concerning_features);
  results.append(element('h2', '', 'Questionnaire suggestions'));
  results.append(element('p', '', 'Suggested answers for the patient to confirm or change.'));
  renderChips('Colours', prefill.colors);
  renderChips('Looks', prefill.looks);
  renderChips('Red flags', prefill.redFlags);
  results.append(element('p', 'disclaimer', analysis.disclaimer));
}

// ---------------------------------------------------------------- events

fileInput.addEventListener('change', () => {
  previews.replaceChildren();
  const files = selectedFiles();
  for (const file of files) {
    const image = element('img');
    image.alt = 'Selected photograph';
    image.src = URL.createObjectURL(file);
    image.onload = () => URL.revokeObjectURL(image.src);
    previews.append(image);
  }
  runButton.disabled = files.length === 0;
  setStatus(fileInput.files.length > MAX_IMAGES ? `Only the first ${MAX_IMAGES} photographs are used.` : '');
});

runButton.addEventListener('click', async () => {
  const mode = document.querySelector('input[name="mode"]:checked').value;
  runButton.disabled = true;
  results.hidden = true;
  results.replaceChildren();
  setStatus('Analyzing...');

  try {
    const images = await Promise.all(selectedFiles().map(readAsDataUrl));
    if (mode === 'parameters') {
      renderParameters(await callService('/v1/skin-parameters', images));
    } else {
      const [analysis, prefill] = await Promise.all([
        callService('/v1/analyze', images),
        callService('/v1/questionnaire-prefill', images),
      ]);
      renderLesion(analysis, prefill);
    }
    results.hidden = false;
    setStatus('Done.');
    results.scrollIntoView({ behavior: 'smooth', block: 'start' });
  } catch (error) {
    setStatus(error.message || 'The analysis failed.', true);
  } finally {
    runButton.disabled = selectedFiles().length === 0;
  }
});
