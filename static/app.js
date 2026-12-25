const form = document.querySelector('#evaluate-form');
const urlInput = document.querySelector('#document-url');
const sampleButton = document.querySelector('#sample-button');
const evaluateButton = document.querySelector('#evaluate-button');
const loading = document.querySelector('#loading');
const errorBox = document.querySelector('#error');
const report = document.querySelector('#report');

sampleButton.addEventListener('click', () => runEvaluation('sample://adr'));
form.addEventListener('submit', event => {
  event.preventDefault();
  if (urlInput.value.trim()) runEvaluation(urlInput.value.trim());
});

async function runEvaluation(url) {
  errorBox.classList.add('hidden');
  report.classList.add('hidden');
  loading.classList.remove('hidden');
  evaluateButton.disabled = true;
  try {
    const response = await fetch('/api/evaluate', {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({url})
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || 'Evaluation request failed.');
    renderReport(payload);
  } catch (error) {
    errorBox.textContent = error.message || 'Could not reach the evaluator.';
    errorBox.classList.remove('hidden');
  } finally {
    loading.classList.add('hidden');
    evaluateButton.disabled = false;
  }
}

function renderReport(data) {
  report.replaceChildren();
  const head = document.createElement('div');
  head.className = 'report-head';
  head.innerHTML = `<div><h2></h2><p></p></div><span class="report-tag">EVALUATION COMPLETE</span>`;
  head.querySelector('h2').textContent = data.title;
  head.querySelector('p').textContent = data.source;
  report.append(head);
  report.append(makeCard('Holistic review', data.holistic, true));
  for (const section of data.sections) report.append(makeCard(section.section, section, false));
  report.classList.remove('hidden');
}

function makeCard(title, result, overall) {
  const card = document.createElement('article');
  card.className = `card${overall ? ' overall' : ''}`;
  const top = document.createElement('div');
  top.className = 'card-top';
  top.innerHTML = `<span class="card-label"></span><span class="status"></span><span class="score"><b></b> / 100</span>`;
  top.querySelector('.card-label').textContent = overall ? 'OVERALL STRUCTURE' : title.toUpperCase();
  const status = top.querySelector('.status');
  status.classList.add(result.status);
  status.textContent = result.status.replace('_', ' ');
  top.querySelector('.score b').textContent = result.score;
  card.append(top);
  if (overall) {
    const summary = document.createElement('p');
    summary.className = 'summary';
    summary.textContent = result.strengths[0] || result.issues[0] || 'Review completed.';
    card.append(summary);
  }
  const grid = document.createElement('div');
  grid.className = 'feedback-grid';
  for (const [label, items] of [['Strengths', result.strengths], ['Issues', result.issues], ['Suggestions', result.suggestions]]) {
    const column = document.createElement('div');
    column.className = 'feedback';
    const heading = document.createElement('h4'); heading.textContent = label;
    column.append(heading);
    if (items?.length) {
      const list = document.createElement('ul');
      for (const item of items) { const li = document.createElement('li'); li.textContent = item; list.append(li); }
      column.append(list);
    } else {
      const empty = document.createElement('span'); empty.className = 'empty'; empty.textContent = 'Nothing flagged'; column.append(empty);
    }
    grid.append(column);
  }
  card.append(grid);
  return card;
}
