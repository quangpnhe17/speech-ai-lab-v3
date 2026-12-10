import { computed, reactive } from 'vue'

/**
 * One shared audio player for the whole app: list rows toggle it, the global player bar (App.vue) shows and
 * controls it. Only one clip plays at a time; switching rows replaces the source.
 */
const state = reactive({
  id: '' as string,
  url: '' as string,
  label: '' as string,
  playing: false,
  loading: false,
  time: 0,
  duration: 0,
  error: '' as string,
})

let el: HTMLAudioElement | null = null

function audio(): HTMLAudioElement {
  if (el) return el
  el = new Audio()
  el.preload = 'metadata'
  el.addEventListener('play', () => { state.playing = true })
  el.addEventListener('pause', () => { state.playing = false })
  el.addEventListener('ended', () => { state.playing = false; state.time = state.duration })
  el.addEventListener('timeupdate', () => { state.time = el!.currentTime })
  el.addEventListener('loadedmetadata', () => { state.duration = Number.isFinite(el!.duration) ? el!.duration : 0 })
  el.addEventListener('waiting', () => { state.loading = true })
  el.addEventListener('canplay', () => { state.loading = false })
  el.addEventListener('error', () => {
    state.loading = false
    state.playing = false
    state.error = 'Không phát được file âm thanh (file không tồn tại hoặc không đọc được).'
  })
  return el
}

async function toggle(id: string, url: string, label: string) {
  const a = audio()
  if (state.id === id && state.url === url) {
    if (a.paused) await a.play().catch(() => undefined)
    else a.pause()
    return
  }
  a.pause()
  Object.assign(state, { id, url, label, time: 0, duration: 0, error: '', loading: true })
  a.src = url
  await a.play().catch((e) => {
    if ((e as DOMException)?.name !== 'AbortError') state.error = 'Trình duyệt chặn phát âm thanh hoặc file lỗi.'
    state.loading = false
  })
}

function seek(t: number) {
  const a = audio()
  if (Number.isFinite(t)) a.currentTime = Math.max(0, Math.min(t, state.duration || t))
}

function close() {
  if (el) {
    el.pause()
    el.removeAttribute('src')
    el.load()
  }
  Object.assign(state, { id: '', url: '', label: '', playing: false, loading: false, time: 0, duration: 0, error: '' })
}

export function useAudioPlayer() {
  return {
    state,
    active: computed(() => !!state.id),
    isPlaying: (id: string) => state.id === id && state.playing,
    isCurrent: (id: string) => state.id === id,
    toggle,
    seek,
    close,
  }
}
