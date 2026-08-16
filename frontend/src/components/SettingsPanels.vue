<script setup lang="ts">
import type { Settings } from '../types'

defineProps<{
  open: boolean
  defaultDir: string
}>()
defineEmits<{ openSettings: [] }>()

// One shared object rather than two dozen refs; App owns it, this only edits it.
const s = defineModel<Settings>({ required: true })
</script>

<template>
  <!-- One disclosure, two sections: everyday choices, then the power features.
       Every field and every toggle is one cell of the same three-column grid, so
       all four blocks share their column edges and nothing sets its own width. -->
  <div class="panel" :class="{ open }">
   <div class="panelinner">
    <section class="optsec">
      <h3>Downloading</h3>
      <div class="grid3">
      <label>
        <span>Save to folder</span>
        <input v-model="s.out_dir" type="text" :placeholder="defaultDir" />
      </label>
      <label>
        <span>Save only part of it</span>
        <input v-model="s.section" type="text" placeholder="1:30-4:00" />
      </label>
      <label>
        <span>Organize into folders</span>
        <select v-model="s.layout">
          <option value="flat">All in one folder</option>
          <option value="uploader">A folder per channel</option>
          <option value="plex">Show / season folders</option>
        </select>
      </label>
      <label>
        <span>Stop a live stream after</span>
        <input v-model="s.live_duration" type="text" placeholder="5:00" />
      </label>
    </div>

    <div class="switches">
      <label>
        <input v-model="s.audio_only" type="checkbox" />
        <span>Audio only<em>Save an MP3 instead of video</em></span>
      </label>
      <label>
        <input v-model="s.subtitles" type="checkbox" />
        <span>Subtitles<em>Save as a separate file</em></span>
      </label>
      <label>
        <input v-model="s.embed_subs" type="checkbox" />
        <span>Subtitles inside the video<em>Built into the file</em></span>
      </label>
      <label>
        <input v-model="s.thumbnail" type="checkbox" />
        <span>Cover image<em>Use the thumbnail as artwork</em></span>
      </label>
      <label>
        <input v-model="s.sponsorblock" type="checkbox" />
        <span>Skip sponsor segments<em>Cuts sponsor reads out</em></span>
      </label>
      <label>
        <input v-model="s.playlist" type="checkbox" />
        <span>Whole playlist<em>Every video, not just this one</em></span>
      </label>
      <label>
        <input v-model="s.split_chapters" type="checkbox" />
        <span>One file per chapter<em>Splits at chapter marks</em></span>
      </label>
      <label>
        <input v-model="s.live_from_start" type="checkbox" />
        <span>Live: start from the beginning<em>Rewinds to the stream start</em></span>
      </label>
    </div>

      <div class="hint">
        Drag a link from any browser onto this window to save it. Clipboard watching,
        notifications and the default folder live in
        <button class="linkish" @click="$emit('openSettings')">Settings</button>.
      </div>
    </section>

    <section class="optsec">
      <h3>Advanced</h3>
      <div class="grid3">
      <label>
        <span>Sign in as me, using cookies from</span>
        <select v-model="s.cookies_from_browser">
          <option value="">Don't use my cookies</option>
          <option>chrome</option><option>safari</option><option>firefox</option>
          <option>edge</option><option>brave</option><option>chromium</option>
          <option>vivaldi</option><option>opera</option>
        </select>
      </label>
      <label>
        <span>Referer</span>
        <input v-model="s.referer" type="text" placeholder="https://site.example/" />
      </label>
      <label>
        <span>Proxy</span>
        <input v-model="s.proxy" type="text" placeholder="socks5://127.0.0.1:1080" />
      </label>

      <label>
        <span>Transfer method</span>
        <select v-model="s.downloader">
          <option value="native">Built-in (live progress)</option>
          <option value="aria2c">aria2c (progress is estimated)</option>
        </select>
      </label>
      <label>
        <span>Parallel pieces</span>
        <input v-model="s.connections" type="text" placeholder="8" />
      </label>
      <label>
        <span>Speed limit, bytes/s</span>
        <input v-model="s.rate_limit" type="text" placeholder="unlimited" />
      </label>

      <label>
        <span>File container</span>
        <select v-model="s.remux">
          <option value="">Leave as-is</option>
          <option value="mp4">mp4</option>
          <option value="mkv">mkv</option>
          <option value="webm">webm</option>
        </select>
      </label>
      <label>
        <span>Filename pattern</span>
        <input v-model="s.template" type="text" placeholder="%(title)s [%(id)s].%(ext)s" />
      </label>
    </div>

      <div class="hint">
        Cookies let vidgrab reach videos your own account can see. Encrypted (DRM)
        videos are refused either way.
      </div>
    </section>
   </div>
  </div>
</template>
