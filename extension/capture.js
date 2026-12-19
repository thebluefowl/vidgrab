// If vidgrab opened this page (#vidgrab-capture=<ticket>), remove the marker so
// the site never sees it and tell the worker to watch this tab's traffic.
(() => {
  const parts = location.hash.slice(1).split('&')
  const mark = parts.find((p) => p.startsWith('vidgrab-capture='))
  if (!mark) return
  const rest = parts.filter((p) => p !== mark).join('&')
  history.replaceState(history.state, '', location.pathname + location.search + (rest ? '#' + rest : ''))
  chrome.runtime.sendMessage({ type: 'capture', ticket: mark.slice('vidgrab-capture='.length) })
})()
