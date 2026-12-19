(() => {
  const mediaPattern = /\.(m3u8|mpd|mp4|webm|mkv|mov|m4v|avi|flv|ts)(?:[?#]|$)/i
  const manifestPattern = /(?:m3u8|mpd)(?:[?#]|$)/i

  function absolute(value) {
    try { return new URL(value, location.href).href } catch { return '' }
  }

  function add(found, value, kind) {
    const url = absolute(value)
    if (!url || !/^https?:$/.test(new URL(url).protocol)) return
    if (!found.some((item) => item.url === url)) found.push({ url, kind })
  }

  const found = []
  document.querySelectorAll('video, audio').forEach((element) => {
    add(found, element.currentSrc || element.src, 'media element')
    element.querySelectorAll('source[src]').forEach((source) => add(found, source.src, 'source element'))
  })

  try {
    performance.getEntriesByType('resource').forEach((entry) => {
      if (mediaPattern.test(entry.name)) add(found, entry.name, manifestPattern.test(entry.name) ? 'stream manifest' : 'media request')
    })
  } catch {
    // Some browser contexts do not expose resource timing entries.
  }

  document.querySelectorAll('a[href], link[href]').forEach((element) => {
    if (mediaPattern.test(element.href)) add(found, element.href, 'media link')
  })

  return found.slice(0, 30)
})()
