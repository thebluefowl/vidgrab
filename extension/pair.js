// Runs only on vidgrab's own /pair page: hands the one-time code to the worker.
// The reply usually lands after the page has loaded, when DOMContentLoaded has already fired.
const status = (t) => {
  const set = () => { document.getElementById('s').textContent = t }
  document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', set) : set()
}
const code = new URLSearchParams(location.search).get('code')
chrome.runtime.sendMessage({ type: 'pair', code }).then(
  (r) => status(r?.ok ? 'Connected ✓ You can close this tab.' : `Could not connect: ${r?.error || 'unknown error'}`),
  (e) => status(`Could not connect: ${e.message}`),
)
