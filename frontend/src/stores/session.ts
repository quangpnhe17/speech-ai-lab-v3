// Long-running activities that must survive navigation and language switches (the views are kept alive);
// the header shows them so the user can return while reading the guide or the knowledge center.
import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useSessionStore = defineStore('session', () => {
  const live = ref<{ state: string; durationS: number } | null>(null)
  const benchmark = ref<{ status: string; pct: number | null } | null>(null)
  const transcription = ref<{ status: string; pct: number | null } | null>(null)
  return { live, benchmark, transcription }
})
