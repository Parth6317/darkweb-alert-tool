(() => {
  const label = $('worker-status');
  let updating = false;
  async function sync(action) {
    if (updating) return;
    updating = true;
    try {
      const options = {};
      if (action) {
        const body = new FormData();
        body.set('csrf',form.elements.csrf.value);
        body.set('action',action);
        body.set('minutes',$('minutes').value);
        Object.assign(options,{method:'POST',body});
      }
      const response = await fetch('/api/desktop',options);
      if (!response.ok) throw Error();
      const data = await response.json();
      label.textContent = data.message + (data.interval ? ' / Every '+data.interval+' min' : '');
      $('stop-watch').hidden = !data.active;
      for (const id of ['minutes','start-watch','once']) $(id).disabled = data.active;
    } catch {
      label.textContent = 'Desktop connection lost. Reopen from the tray.';
    } finally { updating=false; }
  }
  $('once').onclick = () => sync('once');
  $('start-watch').onclick = () => sync('start');
  $('stop-watch').onclick = () => sync('stop');
  sync();
  setInterval(()=>sync(),3000);
})();
