<script setup lang="ts">
import { computed } from 'vue'
import { FileAudio, Loader2, Pause, Play, X } from 'lucide-vue-next'
import { useAudioPlayer } from '../../composables/useAudioPlayer'

// Global "now playing" bar for the shared player; appears only while a clip is loaded.
const player = useAudioPlayer()
const s = player.state

function fmt(t: number) {
  const v = Math.max(0, Math.floor(t || 0))
  return `${String(Math.floor(v / 60)).padStart(2, '0')}:${String(v % 60).padStart(2, '0')}`
}
const pct = computed(() => (s.duration > 0 ? Math.min(100, (s.time / s.duration) * 100) : 0))
</script>

<template>
  <div v-if="player.active.value" class="apbar" role="region" aria-label="Trình phát âm thanh">
    <button class="apbar-main" :title="s.playing ? 'Tạm dừng' : 'Phát'" @click="player.toggle(s.id, s.url, s.label)">
      <Loader2 v-if="s.loading" :size="16" class="apbar-spin" />
      <Pause v-else-if="s.playing" :size="16" />
      <Play v-else :size="16" style="margin-left:2px;" />
    </button>
    <FileAudio :size="16" class="apbar-icon" />
    <div class="apbar-name" :title="s.label">{{ s.label }}</div>
    <span class="apbar-time">{{ fmt(s.time) }}</span>
    <input
      class="apbar-seek"
      type="range"
      min="0"
      :max="s.duration || 0"
      step="0.1"
      :value="s.time"
      :style="{ '--pct': pct + '%' }"
      aria-label="Tua"
      @input="(e) => player.seek(Number((e.target as HTMLInputElement).value))"
    />
    <span class="apbar-time">{{ fmt(s.duration) }}</span>
    <span v-if="s.error" class="apbar-err">{{ s.error }}</span>
    <button class="apbar-close" title="Đóng trình phát" @click="player.close()"><X :size="15" /></button>
  </div>
</template>

<style scoped>
.apbar {
  position: fixed; left: 248px; right: 24px; bottom: 16px; z-index: 40;
  display: flex; align-items: center; gap: 10px; height: 52px; padding: 0 12px;
  background: #fff; border: 1px solid var(--v3-border, #e5e7eb); border-radius: 6px;
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.08);
}
.apbar-main {
  width: 34px; height: 34px; border-radius: 50%; border: 0; background: var(--v3-green, #16794c); color: #fff;
  display: inline-flex; align-items: center; justify-content: center; cursor: pointer; flex: none;
}
.apbar-icon { color: var(--v3-text-secondary, #64748b); flex: none; }
.apbar-name { font-size: 13px; font-weight: 600; max-width: 280px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.apbar-time { font-size: 12px; color: var(--v3-text-secondary, #64748b); font-variant-numeric: tabular-nums; flex: none; }
.apbar-seek {
  flex: 1; min-width: 120px; height: 4px; appearance: none; border-radius: 2px; cursor: pointer;
  background: linear-gradient(to right, var(--v3-green, #16794c) var(--pct), #e2e8f0 var(--pct));
}
.apbar-seek::-webkit-slider-thumb { appearance: none; width: 12px; height: 12px; border-radius: 50%; background: var(--v3-green, #16794c); }
.apbar-err { font-size: 12px; color: #b91c1c; }
.apbar-close { border: 0; background: transparent; color: var(--v3-text-secondary, #64748b); cursor: pointer; padding: 4px; display: inline-flex; }
.apbar-spin { animation: apbar-spin 1s linear infinite; }
@keyframes apbar-spin { to { transform: rotate(360deg); } }
</style>
