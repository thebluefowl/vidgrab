// Every frame: report the <video> elements (never the page contents) to the worker, which
// uses them to tell the main video from ads and previews. Stays in the browser.
(() => {
  let sent = false
  const report = () => {
    const list = [...document.querySelectorAll('video')].map((v) => {
      const r = v.getBoundingClientRect()
      const vw = Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0))
      const vh = Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0))
      return { duration: v.duration, w: v.videoWidth, h: v.videoHeight, vw, vh,
        playing: !v.paused && !v.ended && v.readyState > 2, muted: v.muted || v.volume === 0,
        src: /^https?:/.test(v.currentSrc) ? v.currentSrc : '' }
    })
    if (!list.length && !sent) return
    sent = list.length > 0
    chrome.runtime.sendMessage({ type: 'videos', list }).catch(() => {})
  }
  setInterval(report, 2000)
})()
