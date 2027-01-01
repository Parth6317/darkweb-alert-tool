const $ = id => document.getElementById(id);
const rows = [...document.querySelectorAll('tbody tr')];
const dialog = document.querySelector('dialog');
const form = $('review');
let page = 1, day = '', selected;
const cell = (row, n) => row.cells[n].textContent;
const dateKey = d => [d.getFullYear(), String(d.getMonth()+1).padStart(2,'0'),
  String(d.getDate()).padStart(2,'0')].join('-');

function render() {
  const query = $('query').value.trim().toLowerCase();
  const matches = rows.filter(row =>
    (!day || cell(row,2).startsWith(day)) &&
    (!$('state').value || cell(row,4) === $('state').value) &&
    (!$('level').value || cell(row,3) === $('level').value) &&
    [0,1].some(n => cell(row,n).toLowerCase().includes(query)));
  const pages = Math.max(1, Math.ceil(matches.length/10));
  page = Math.min(page, pages);
  const visible = new Set(matches.slice((page-1)*10,page*10));
  const filtered = new Set(matches);
  rows.forEach(row => {
    row.hidden = !visible.has(row);
    row.classList.toggle('filtered', filtered.has(row));
  });
  $('count').textContent = matches.length + (day ? ' · '+day : '');
  $('empty').hidden = matches.length > 0;
  $('page').textContent = 'Page '+page+' of '+pages;
  $('prev').disabled = page === 1;
  $('next').disabled = page === pages;
}

function charts() {
  const days = Number($('period').value);
  const counts = {};
  for (let i=days-1; i>=0; i--) {
    const d = new Date();
    d.setDate(d.getDate()-i);
    counts[dateKey(d)] = 0;
  }
  const states = [...form.elements.status.options].map(o => o.value);
  const totals = states.map(() => 0);
  for (const row of rows) {
    const key = cell(row,2).slice(0,10);
    if (Object.hasOwn(counts,key)) counts[key]++;
    totals[states.indexOf(cell(row,4))]++;
  }
  const peak = Math.max(1,...Object.values(counts));
  $('bars').replaceChildren();
  for (const [key,value] of Object.entries(counts)) {
    const bar = document.createElement('button');
    bar.title = key+' · '+value+' alerts';
    bar.setAttribute('aria-label', bar.title);
    bar.setAttribute('aria-pressed', day === key);
    const column = document.createElement('i');
    column.style.height = Math.max(3,value/peak*106)+'px';
    bar.append(value,column,key.slice(8));
    bar.onclick = () => { day = day === key ? '' : key; page=1; charts(); render(); };
    $('bars').append(bar);
  }
  let start = 0;
  const segments = totals.map((n,i) => {
    const entry = $('legend').children[i];
    entry.querySelector('b').textContent = n;
    const color = getComputedStyle(entry.querySelector('i')).backgroundColor;
    const end = start + 360*n/(rows.length || 1);
    const segment = color+' '+start+'deg '+end+'deg';
    start = end;
    return segment;
  });
  $('ring').style.background = rows.length ? 'conic-gradient('+segments.join(',')+')' : '#253447';
  $('ring').firstChild.textContent = rows.length;
}

for (const id of ['query','state','level']) $(id).oninput = () => {page=1; render();};
$('period').onchange = () => {day=''; page=1; charts(); render();};
$('prev').onclick = () => {page--; render();};
$('next').onclick = () => {page++; render();};
$('reset').onclick = () => {
  for (const id of ['query','state','level']) $(id).value = '';
  day=''; page=1; charts(); render();
};
document.querySelector('tbody').onclick = event => {
  if (!event.target.matches('button')) return;
  const row = event.target.closest('tr');
  selected = row;
  $('title').textContent = cell(row,0);
  $('site').textContent = cell(row,1);
  form.elements.severity.value = cell(row,3);
  form.elements.status.value = cell(row,4);
  $('error').textContent = '';
  $('history').textContent = 'Loading changes...';
  dialog.showModal();
  loadHistory(row);
};
$('cancel').onclick = () => dialog.close();
$('print').onclick = () => window.print();

async function loadHistory(row) {
  try {
    const response = await fetch('/api/alerts/'+row.dataset.id+'/history');
    if (!response.ok) throw Error();
    const events = await response.json();
    if (selected !== row) return;
    $('history').textContent = events.length ? '' : 'No changes recorded.';
    for (const item of events) {
      const line = document.createElement('p');
      line.textContent = item.changed+' | '+item.old_status+' / '+item.old_severity+
        ' -> '+item.status+' / '+item.severity;
      $('history').append(line);
    }
  } catch {
    if (selected === row) $('history').textContent = 'Could not load history.';
  }
}

form.onsubmit = async event => {
  event.preventDefault();
  const row = selected, body = new FormData(form);
  try {
    const response = await fetch('/api/alerts/'+row.dataset.id, {method:'POST', body});
    if (response.status !== 204) throw Error();
    ['severity','status'].forEach((name,i) => {
      const span = row.cells[i+3].firstChild;
      span.dataset.value = span.textContent = body.get(name);
    });
    if (selected === row) dialog.close();
    charts(); render();
  } catch {
    $('error').textContent = 'Save failed. Refresh and sign in again if needed.';
  }
};
charts(); render();
setInterval(async () => {
  try {
    const response = await fetch('/');
    if (response.redirected) return location.replace('/login');
    if (!response.ok) throw Error();
    const doc = new DOMParser().parseFromString(await response.text(),'text/html');
    if (dialog.open) return;
    $('last').textContent = doc.getElementById('last').textContent;
    if (doc.querySelector('tbody').innerHTML !== document.querySelector('tbody').innerHTML) {
      document.querySelector('tbody').replaceChildren(...doc.querySelectorAll('tbody tr'));
      rows.length = 0;
      document.querySelectorAll('tbody tr').forEach(row => rows.push(row));
      $('empty').textContent = doc.getElementById('empty').textContent;
      charts(); render();
    }
  } catch { $('last').textContent = 'Refresh failed · Showing saved view'; }
}, 30000);
