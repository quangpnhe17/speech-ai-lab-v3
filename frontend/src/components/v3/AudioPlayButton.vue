<script setup lang="ts">
import { computed } from 'vue'
import { Loader2, Pause, Play } from 'lucide-vue-next'
import { useAudioPlayer } from '../../composables/useAudioPlayer'

// Row-level play/pause for an audio sample; drives the shared player (bar shown in App.vue).
const props = defineProps<{ id: string; url: string; label: string }>()
const player = useAudioPlayer()
const playing = computed(() => player.isPlaying(props.id))
const loading = computed(() => player.isCurrent(props.id) && player.state.loading)
</script>

<template>
  <button
    class="apb"
    :class="{ on: player.isCurrent(id) }"
    :title="playing ? 'Tạm dừng' : 'Nghe'"
    :aria-label="playing ? `Tạm dừng ${label}` : `Nghe ${label}`"
    @click.stop="player.toggle(id, url, label)"
  >
    <Loader2 v-if="loading" :size="13" class="apb-spin" />
    <Pause v-else-if="playing" :size="13" />
    <Play v-else :size="13" style="margin-left:1px;" />
  </button>
</template>

<style scoped>
.apb {
  width: 28px; height: 28px; border-radius: 50%; border: 1px solid var(--v3-border, #e5e7eb); background: #fff;
  color: var(--v3-green, #16794c); display: inline-flex; align-items: center; justify-content: center; cursor: pointer;
  flex: none;
}
.apb:hover { background: var(--v3-green-soft, #e8f5ee); }
.apb.on { background: var(--v3-green, #16794c); border-color: var(--v3-green, #16794c); color: #fff; }
.apb-spin { animation: apb-spin 1s linear infinite; }
@keyframes apb-spin { to { transform: rotate(360deg); } }
</style>
