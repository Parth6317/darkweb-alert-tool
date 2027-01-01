let toastTimer;
function notifyUser(message) {
  const toast = document.getElementById('toast');
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(()=>toast.hidden=true,2600);
}
const controls = [...document.querySelectorAll('.options select')];
for (const control of controls) {
  control.value = prefs[control.id];
  if (!control.value) control.value = prefs[control.id] = defaults[control.id];
  control.onchange = () => {
    savePref(control.id,control.value);
    page=1;
    render();
    scheduleRefresh();
    notifyUser('Display preferences updated');
  };
}
document.getElementById('defaults').onclick = () => {
  for (const [key,value] of Object.entries(defaults)) savePref(key,value);
  controls.forEach(c=>c.value=prefs[c.id]);
  page=1;
  render();
  scheduleRefresh();
  notifyUser('Defaults restored');
};

function analytics(days,counts,totals,states) {
  document.querySelectorAll('button.metric').forEach((card,i)=>{
    const state = states[i-1] || '';
    const value = i ? totals[i-1] : rows.length;
    card.querySelector('strong').textContent = value;
    card.querySelector('em').textContent = i ?
      (rows.length ? Math.round(100*value/rows.length)+'% of alerts' : 'No data') : 'All time';
    card.onclick = () => {
      $('reset').click();
      $('state').value = state;
      render();
      location.hash = 'alerts';
    };
  });
  const previousStart = new Date();
  previousStart.setDate(previousStart.getDate()-2*days+1);
  const start = Object.keys(counts)[0];
  const previous = rows.filter(row=>{
    const date = cell(row,2).slice(0,10);
    return date >= dateKey(previousStart) && date < start;
  }).length;
  const total = Object.values(counts).reduce((a,b)=>a+b,0);
  const delta = total-previous;
  $('comparison').textContent = total+' alerts in '+days+' days · '+(delta>0?'+':'')+
    delta+' vs previous '+days+' days';
  const cohort = rows.filter(row=>Object.hasOwn(counts,cell(row,2).slice(0,10)));
  $('scope').textContent = 'Last '+days+' days · Select a severity to see matching alerts below.';
  $('distribution').replaceChildren();
  for (const option of [...$('level').options].slice(1)) {
    const n = cohort.filter(row=>cell(row,3)===option.value).length;
    const item = document.createElement('button');
    const meter = document.createElement('progress');
    meter.max = total || 1;
    meter.value = n;
    item.append(option.value,meter,String(n));
    item.onclick = () => {
      $('reset').click();
      $('level').value = option.value;
      range = Object.keys(counts);
      render();
      document.querySelector('.log').scrollIntoView({block:'start'});
    };
    $('distribution').append(item);
  }
}
