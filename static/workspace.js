const titles = new Map(Object.entries({
  analytics:'Analytics', settings:'Settings',
  overview:'Alert overview', search:'Live search', alerts:'Alerts',
  reports:'Reports', tor:'Tor status'
}));
function navigate() {
  const hash = location.hash.slice(1);
  const current = titles.has(hash) && document.querySelector('[data-key="'+hash+'"]') ? hash : 'overview';
  $('headline').textContent = titles.get(current);
  $('last').hidden = current !== 'overview';
  document.querySelectorAll('[data-view]').forEach(panel => {
    panel.hidden = !panel.dataset.view.split(' ').includes(current);
  });
  document.querySelectorAll('[data-key]').forEach(a => {
    if (a.dataset.key === current) a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  });
  window.scrollTo(0,0);
}
window.addEventListener('hashchange',navigate);
navigate();

if (!demoMode) {
async function checkTor() {
  $('recheck').disabled = true;
  try {
    const response = await fetch('/api/tor');
    if (!response.ok) throw Error();
    const state = await response.json();
    const label = state.online ? 'Proxy online' : 'Proxy offline';
    $('signal').textContent = label;
    $('signal').dataset.online = state.online;
    $('tor-state').textContent = label;
    $('bootstrap').hidden = state.progress === null;
    $('bootstrap').value = state.progress || 0;
    $('diagnostic').textContent = !state.online ?
      'No SOCKS response. Check the configured proxy address and start Tor.' :
      state.progress === null ? 'SOCKS responded. Tor bootstrap progress is unavailable.' :
      'Last reported bootstrap: '+state.progress+'%. Individual sites may still be unavailable.';
    $('manager').textContent = state.notice || (state.managed ?
      'Portable Tor supervision enabled. Checks every 30 seconds.' : 'Tor is managed separately.');
  } catch {
    $('signal').textContent = $('tor-state').textContent = 'Status unavailable';
    $('signal').dataset.online = false;
    $('bootstrap').hidden = true;
    $('diagnostic').textContent = 'Could not reach the dashboard server.';
    $('manager').textContent = '';
  } finally { $('recheck').disabled = false; }
}
$('recheck').onclick = checkTor;
checkTor();
setInterval(checkTor, 15000);

const searchForm = $('page-search');
const output = $('page-result');
const recent = $('recent');
const meter = $('search-progress');
let active;
function rememberQuery(query) {
  if (!$('remember').checked) return;
  for (const item of [...recent.children]) if (item.textContent === query) item.remove();
  const item = document.createElement('button');
  item.textContent = query;
  item.onclick = () => {
    if (active) return;
    searchForm.elements.query.value = query;
    searchForm.elements.query.focus();
    output.replaceChildren();
  };
  recent.prepend(item);
  if (recent.children.length > 5) recent.lastChild.remove();
}
$('remember').onchange = () => recent.replaceChildren();
$('forget').onclick = () => {
  if (active) active.abort();
  searchForm.elements.query.value = '';
  recent.replaceChildren();
  output.replaceChildren();
};
searchForm.oninput = () => output.replaceChildren();

function showResult(url, result) {
  const card = document.createElement('article');
  const title = document.createElement('strong');
  title.textContent = url;
  const status = document.createElement('div');
  status.textContent = result.error || (result.count === 0 ? 'No matches on this page.' :
    result.count + (result.count === 1 ? ' match' : ' matches') +
    (result.count > 3 ? ' · first 3 shown' : ''));
  card.append(title,status);
  for (const excerpt of result.excerpts || []) {
    const line = document.createElement('p');
    const mark = document.createElement('mark');
    mark.textContent = excerpt.hit;
    line.append(excerpt.before,mark,excerpt.after);
    card.append(line);
  }
  output.append(card);
}

searchForm.onsubmit = async event => {
  event.preventDefault();
  if (active) return;
  const body = new FormData(searchForm);
  const query = body.get('query').trim();
  if (!query) { output.textContent = 'Enter a word or phrase.'; return; }
  const options = [...searchForm.elements.source.options];
  const urls = body.get('source') === '*' ?
    options.map(o=>o.value).filter(v=>v!=='*') : [body.get('source')];
  rememberQuery(query);
  active = new AbortController();
  const controls = [...searchForm.elements];
  controls.forEach(c=>c.disabled=true);
  const info = document.createElement('div');
  output.replaceChildren(info);
  meter.max = urls.length;
  meter.value = 0;
  meter.hidden = false;
  $('forget').textContent = 'Cancel and clear';
  let failed = 0;
  try {
    for (const [i,url] of urls.entries()) {
      info.textContent = 'Checking page '+(i+1)+' of '+urls.length+'…';
      body.set('source',url);
      const response = await fetch('/api/search',{method:'POST',body,signal:active.signal});
      if (response.status === 403) throw Error();
      const result = await response.json();
      if (active.signal.aborted) break;
      if (result.error) failed++;
      showResult(url,result);
      meter.value = i+1;
    }
    info.textContent = (urls.length-failed)+' of '+urls.length+' pages searched · '+failed+' unavailable';
  } catch {
    if (!active.signal.aborted) info.textContent = 'Search interrupted. Refresh and retry.';
  } finally {
    controls.forEach(c=>c.disabled=false);
    $('forget').textContent = 'Clear search';
    meter.hidden = true;
    active = null;
  }
};
}
