<script setup lang="ts">
import type { Settings } from '../types'

defineProps<{
  open: boolean
  defaultDir: string
  /** The native folder picker exists only inside the app window. */
  canChoose: boolean
}>()
defineEmits<{ chooseFolder: [] }>()

// One shared object rather than two dozen refs; App owns it, this only edits it.
const s = defineModel<Settings>({ required: true })
</script>

<template>
  <!-- What the next download's files look like. App-wide preferences live on the Settings page. -->
  <div class="panel" :class="{ open }">
   <div class="panelinner">
    <section class="optsec">
      <h4>Files</h4>
      <div class="grid3">
        <label class="folder">
          <span>Save to</span>
          <span class="with-btn">
            <input v-model="s.out_dir" type="text" :placeholder="defaultDir" />
            <button v-if="canChoose" type="button" class="glass-btn" @click="$emit('chooseFolder')">
              Choose…
            </button>
          </span>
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
          <span>File container</span>
          <select v-model="s.remux">
            <option value="">Leave as-is</option>
            <option value="mp4">mp4</option>
            <option value="mkv">mkv</option>
            <option value="webm">webm</option>
          </select>
        </label>
        <label class="wide">
          <span>Filename pattern</span>
          <input v-model="s.template" type="text" placeholder="%(title)s [%(id)s].%(ext)s" />
        </label>
      </div>

      <h4>Content</h4>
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
      </div>

      <h4>Scope</h4>
      <div class="switches">
        <label>
          <input v-model="s.playlist" type="checkbox" />
          <span>Whole playlist<em>Every video, not just this one</em></span>
        </label>
        <label>
          <input v-model="s.split_chapters" type="checkbox" />
          <span>One file per chapter<em>Splits at chapter marks</em></span>
        </label>
      </div>
      <div class="grid3">
        <label>
          <span>Save only part of it</span>
          <input v-model="s.section" type="text" placeholder="1:30-4:00" />
        </label>
      </div>

      <h4>Live</h4>
      <div class="switches">
        <label>
          <input v-model="s.live_from_start" type="checkbox" />
          <span>Live: start from the beginning<em>Rewinds to the stream start</em></span>
        </label>
      </div>
      <div class="grid3">
        <label>
          <span>Stop a live stream after</span>
          <input v-model="s.live_duration" type="text" placeholder="5:00" />
        </label>
      </div>

      <h4>Site</h4>
      <div class="grid3">
        <label class="wide">
          <span>Referer</span>
          <input v-model="s.referer" type="text" placeholder="https://site.example/" />
        </label>
      </div>
    </section>

   </div>
  </div>
</template>
