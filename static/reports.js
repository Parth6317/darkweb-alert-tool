(() => {
  let requestId = 0;
  async function weekly() {
    if (location.hash !== '#reports') return;
    const id = ++requestId;
    const offset = $('week').value;
    const download = $('week-download');
    const stats = $('week-stats');
    try {
      const response = await fetch('/reports/weekly.json?week='+offset);
      if (!response.ok) throw Error();
      const data = await response.json();
      if (id !== requestId) return;
      const delta = data.total-data.previous;
      $('week-dates').textContent = data.start+' to '+data.end+' · '+
        (delta>0?'+':'')+delta+' alerts vs preceding week';
      stats.replaceChildren();
      for (const [name,value] of [['Alerts',data.total],['Unresolved',data.active],
        ['High or critical active',data.urgent],['Identifiers matched',data.coverage?data.matched:'—']]) {
        const card = document.createElement('div');
        card.className = 'metric';
        const title = document.createElement('span');
        const count = document.createElement('strong');
        title.textContent = name;
        count.textContent = value;
        card.append(title,count);
        stats.append(card);
      }
      $('coverage').textContent = data.coverage ?
        data.checked+' identifiers checked over '+data.coverage+' of 7 days.' :
        'No watchlist checks recorded for these dates. Exposure is unknown.';
      download.href = '/reports/weekly.pdf?week='+offset;
      download.hidden = false;
    } catch {
      if (id !== requestId) return;
      stats.replaceChildren();
      $('coverage').textContent = '';
      $('week-dates').textContent = 'Unable to load the weekly report. Reload to retry.';
      download.hidden = true;
    }
  }
  $('week').onchange = () => {
    $('week-download').hidden = true;
    $('week-stats').replaceChildren();
    $('week-dates').textContent = 'Loading…';
    $('coverage').textContent = '';
    weekly();
  };
  window.addEventListener('hashchange',weekly);
  weekly();

  const toggle = $('desktop-toggle');
  const label = $('desktop-state');
  const key = 'shadow.notify';
  const supported = 'Notification' in window && window.isSecureContext;
  let enabled = false;
  try { enabled = localStorage.getItem(key)==='yes'; } catch {}
  const newest = () => Number(rows[0]?.dataset.id || 0);
  let seen = newest();

  function display() {
    const blocked = supported && Notification.permission==='denied';
    toggle.disabled = !supported || (blocked && !enabled);
    toggle.textContent = enabled ? 'Turn off notifications' : 'Enable desktop notifications';
    label.textContent = !supported ? 'This browser does not support desktop notifications here.' :
      blocked ? 'Notifications are blocked in browser settings.' :
      enabled && Notification.permission==='granted' ?
        (Number(prefs.interval) ? 'Enabled for new keyword alerts.' : 'Paused while refresh is manual.') :
      'Off. Enable to request browser permission.';
  }
  function update(value) {
    enabled = value;
    seen = newest();
    try { localStorage.setItem(key,value?'yes':'no'); } catch {}
    display();
  }
  toggle.onclick = async () => {
    if (enabled) return update(false);
    try {
      const permission = await Notification.requestPermission();
      update(permission==='granted');
    } catch { label.textContent = 'Could not request notification permission.'; }
  };
  window.addEventListener('storage',event=>{
    if (event.key===key || event.key===null) {
      enabled = event.newValue==='yes';
      seen = newest();
      display();
    }
  });
  $('interval').addEventListener('change',display);
  $('defaults').addEventListener('click',()=>update(false));
  display();
  window.addEventListener('alerts-refresh',()=>{
    weekly();
    const fresh = rows.filter(row=>Number(row.dataset.id)>seen).length;
    seen = newest();
    if (!enabled || !supported || !fresh || !Number(prefs.interval)) return;
    if (Notification.permission!=='granted') return update(false);
    try {
      const message = new Notification('ShadowWatch',{
        body:fresh+' new keyword alert'+(fresh===1?'':'s')+'. Open the dashboard to review.',
        tag:'shadowwatch-alerts', icon:'/static/shield.svg'
      });
      message.onclick = () => { window.focus(); location.hash='alerts'; message.close(); };
    } catch {
      update(false);
      label.textContent = 'Desktop delivery failed. Check browser support.';
    }
  });
})();
