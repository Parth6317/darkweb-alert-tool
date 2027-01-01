const watch = document.getElementById('watch');
const note = document.getElementById('watch-note');
const breach = document.getElementById('breach');
const findings = document.getElementById('findings');
document.getElementById('refresh-exposure').onclick = () => location.reload();
watch.elements.kind.onchange = () => {
  const kind = watch.elements.kind.value;
  const field = watch.elements.value;
  field.type = kind === 'email' ? 'email' : 'text';
  field.placeholder = {email:'you@example.org',username:'Your username',domain:'example.org'}[kind];
  field.value = '';
};

async function send(path, data) {
  const response = await fetch(path,{method:'POST',body:data});
  if (response.status===403) throw Error('Refresh the page and try again.');
  if (!response.ok) {
    const problem = await response.json().catch(()=>({}));
    throw Error(problem.error || 'Unable to complete the request.');
  }
  return response;
}
watch.onsubmit = async event => {
  event.preventDefault();
  try {
    await send('/api/watchlist',new FormData(watch));
    watch.reset();
    location.reload();
  } catch (error) { note.textContent = error.message; }
};
for (const button of document.querySelectorAll('[data-remove]')) {
  button.onclick = async () => {
    if (!confirm('Remove this identifier and its local sightings? Existing backups are unchanged.')) return;
    const body = new FormData();
    body.set('csrf', watch.elements.csrf.value);
    try {
      await send('/api/watchlist/'+button.dataset.remove+'/remove',body);
      location.reload();
    } catch (error) { note.textContent = error.message; }
  };
}

function plan(types=[]) {
  const tasks = ['Review the affected account through its official website.',
    'Enable multi-factor authentication where available.',
    'Watch for unexpected sign-in prompts and phishing messages.'];
  if (types.includes('Passwords')) tasks.unshift('Replace the affected password and any reused or similar passwords.');
  if (types.some(t=>/credit cards|bank account/i.test(t))) tasks.unshift('Review transactions and contact your bank about unauthorized charges.');
  const steps = document.getElementById('steps');
  steps.replaceChildren();
  for (const task of tasks) {
    const label = document.createElement('label');
    const box = document.createElement('input');
    box.type = 'checkbox';
    label.append(box,' '+task);
    steps.append(label);
  }
}
plan();
if (breach) {
  const button = breach.querySelector('.primary');
  let version=0;
  const clear = () => {
    version++;
    findings.replaceChildren();
    plan();
    breach.elements.consent.checked = false;
  };
  breach.onreset = clear;
  breach.elements.email.oninput = clear;
  breach.onsubmit = async event => {
    event.preventDefault();
    const id = ++version;
    plan();
    const body = new FormData(breach);
    breach.elements.consent.checked = false;
    button.disabled = true;
    findings.textContent = 'Checking Have I Been Pwned…';
    try {
      const response = await send('/api/exposure',body);
      const {breaches} = await response.json();
      if (id !== version) return;
      findings.textContent = breaches.length ? 'Verified breach records: '+breaches.length :
        'No verified public breach records returned.';
      for (const record of breaches) {
        const article = document.createElement('article');
        const name = document.createElement('strong');
        const info = document.createElement('p');
        name.textContent = record.name+' · '+record.date;
        info.textContent = record.classes.join(', ');
        article.append(name,info);
        findings.append(article);
      }
      plan(breaches.flatMap(b=>b.classes));
    } catch (error) {
      if (id === version) findings.textContent = error.message;
    } finally { button.disabled=false; }
  };
}
