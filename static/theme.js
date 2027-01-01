const root = document.documentElement;
const demoMode = location.pathname === '/demo';
const prefix = demoMode ? 'shadow.demo.' : 'shadow.';
const media = matchMedia('(prefers-color-scheme: light)');
const defaults = {appearance:'dark', size:'10', interval:'30', compact:'no'};
function readPref(key) {
  try { return localStorage.getItem(prefix+key) || defaults[key]; }
  catch { return defaults[key]; }
}
const prefs = Object.fromEntries(Object.keys(defaults).map(k=>[k,readPref(k)]));
function applyAppearance() {
  root.dataset.theme = prefs.appearance === 'system' ?
    (media.matches ? 'light' : 'dark') : prefs.appearance;
  root.classList.toggle('compact', prefs.compact === 'yes');
}
function savePref(key,value) {
  prefs[key] = value;
  try { localStorage.setItem(prefix+key,value); } catch {}
  applyAppearance();
}
applyAppearance();
media.addEventListener('change',applyAppearance);
document.addEventListener('DOMContentLoaded',()=>{
  document.getElementById('theme').onclick = () => {
    savePref('appearance',root.dataset.theme === 'light' ? 'dark' : 'light');
    const picker = document.getElementById('appearance');
    if (picker) picker.value = prefs.appearance;
  };
  document.getElementById('collapse').onclick = () =>
    savePref('compact',prefs.compact === 'yes' ? 'no' : 'yes');
});
