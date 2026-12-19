import test from 'node:test'
import assert from 'node:assert/strict'
import { classify, collapse, describe, normalizeUrl, parseDash, parseHls, rank } from './detect.js'

const MASTER = `#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=800000,RESOLUTION=640x360,CODECS="avc1.4d401e,mp4a.40.2"
low/index.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=4000000,RESOLUTION=1920x1080,CODECS="avc1.640028,mp4a.40.2"
high/index.m3u8
`
const MEDIA = (n, end = true) => `#EXTM3U\n${'#EXTINF:10.0,\nseg.ts\n'.repeat(n)}${end ? '#EXT-X-ENDLIST\n' : ''}`

test('HLS master lists variants', () => {
  const m = parseHls(MASTER, 'https://c.example/v/master.m3u8')
  assert.equal(m.kind, 'master')
  assert.equal(m.variants.length, 2)
  assert.equal(m.maxHeight, 1080)
  assert.equal(m.variants[1].url, 'https://c.example/v/high/index.m3u8')
})

test('HLS media playlist: duration, VOD vs live', () => {
  assert.deepEqual([parseHls(MEDIA(60)).duration, parseHls(MEDIA(60)).live], [600, false])
  assert.equal(parseHls(MEDIA(3, false)).live, true)
})

test('HLS DRM detection', () => {
  assert.equal(parseHls('#EXTM3U\n#EXT-X-KEY:METHOD=SAMPLE-AES,URI="skd://x",KEYFORMAT="com.apple.streamingkeydelivery"\n#EXTINF:5,\na.ts').drm, true)
  assert.equal(parseHls('#EXTM3U\n#EXT-X-KEY:METHOD=AES-128,URI="k.key"\n#EXTINF:5,\na.ts').drm, false)
})

test('DASH duration, height, DRM', () => {
  const d = parseDash('<MPD type="static" mediaPresentationDuration="PT1H2M3.5S"><Period><Representation height="720"/><Representation height="1080"/></Period><ContentProtection schemeIdUri="x"/></MPD>')
  assert.equal(d.duration, 3723.5)
  assert.equal(d.maxHeight, 1080)
  assert.equal(d.drm, true)
})

test('classify by response, segments never candidates', () => {
  assert.equal(classify({ url: 'https://a/x', contentType: 'application/vnd.apple.mpegurl' }).kind, 'manifest')
  assert.equal(classify({ url: 'https://a/x.mpd?e=1' }).kind, 'manifest')
  assert.equal(classify({ url: 'https://a/s1.ts', contentType: 'video/mp2t' }).kind, 'segment')
  assert.equal(classify({ url: 'https://a/init.mp4', contentType: 'video/mp4' }).kind, 'segment')
  assert.equal(classify({ url: 'https://a/v.mp4', contentType: 'video/mp4', contentLength: 500 }).kind, 'segment')
  assert.equal(classify({ url: 'https://a/v.mp4', contentType: 'video/mp4', status: 206, contentRange: 'bytes 0-99/90000000' }).size, 90000000)
  assert.equal(classify({ url: 'https://a/v.mp4', contentType: 'application/octet-stream', contentLength: 9e6 }).kind, 'file')
  assert.equal(classify({ url: 'https://a/x.json', contentType: 'application/json' }).kind, '')
})

test('normalizeUrl drops volatile params for comparison only', () => {
  assert.equal(normalizeUrl('https://a/v.m3u8?id=1&token=abc&Expires=9#x'), normalizeUrl('https://a/v.m3u8?token=zzz&id=1'))
  assert.notEqual(normalizeUrl('https://a/v.m3u8?id=1'), normalizeUrl('https://a/v.m3u8?id=2'))
})

const now = 1e6
const hls = (key, o = {}) => ({ key, url: key, kind: 'hls', dirs: [key.replace(/[^/]*$/, '')], hits: 1, lastAt: now, ...o })
const player = { duration: 600, vw: 1280, vh: 720, playing: true, muted: false, src: 'blob:x' }

test('main video: duration match + segments beats an ad', () => {
  const main = hls('https://cdn.example/v/master.m3u8', { duration: 600, height: 1080 })
  const ad = hls('https://pubads.doubleclick.net/ad.m3u8', { duration: 15 })
  const r = rank([ad, main], [player], [{ dir: 'https://cdn.example/v/high/', at: now - 1000 }], now)
  assert.equal(r[0].s, main)
  assert.equal(r[0].main, true)
  assert.deepEqual(r[1].reasons, ['Ad'])
})

test('previews and DRM never become the main video', () => {
  const prev = { key: 'https://a/preview.mp4', url: 'https://a/preview.mp4', kind: 'file', size: 2e6, hits: 3, lastAt: now, dirs: [] }
  assert.equal(rank([prev], [], [], now)[0].main, undefined)
  assert.deepEqual(rank([prev], [], [], now)[0].reasons, ['Preview'])
  const drm = hls('https://a/d.m3u8', { drm: true, duration: 600 })
  const r = rank([drm], [player], [{ dir: 'https://a/', at: now }], now)
  assert.equal(r[0].main, undefined)
  assert.equal(describe(r[0]).reasons[0].startsWith('DRM'), true)
})

test('short clip loses to a longer stream; master collapses its variants', () => {
  const master = hls('https://a/m.m3u8', { duration: 900, children: ['https://a/hi.m3u8'], height: 720 })
  const kid = hls('https://a/hi.m3u8', { duration: 900 })
  const clip = hls('https://b/c.m3u8', { duration: 12 })
  assert.equal(collapse([master, kid]).length, 1)
  const r = rank([clip, master, kid], [player], [], now)
  assert.equal(r.length, 2)
  assert.equal(r[0].s, master)
  assert.deepEqual(r[1].reasons, ['Preview'])
})

test('describe formats resolution and duration', () => {
  const d = describe({ s: hls('https://a/m.m3u8', { duration: 754, height: 1080 }), reasons: [], main: true })
  assert.deepEqual([d.type, d.res, d.duration, d.main], ['HLS', '1080p', '12:34', true])
})
