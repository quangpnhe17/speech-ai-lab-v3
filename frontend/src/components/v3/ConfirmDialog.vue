<script setup lang="ts">
import { nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { AlertTriangle, Info, Trash2 } from 'lucide-vue-next'
import { confirmState, settleConfirm } from '../../composables/useConfirm'

// Global confirmation dialog (mounted once in App.vue). Enter = confirm, Esc / backdrop = cancel.
// Destructive dialogs focus "Hủy" first so a stray Enter never deletes anything.
const confirmBtn = ref<HTMLButtonElement | null>(null)
const cancelBtn = ref<HTMLButtonElement | null>(null)

function onKey(e: KeyboardEvent) {
  if (!confirmState.open) return
  if (e.key === 'Escape') {
    e.preventDefault()
    settleConfirm(false)
  }
}

watch(() => confirmState.open, async (open) => {
  if (open) {
    document.addEventListener('keydown', onKey)
    await nextTick()
    ;(confirmState.tone === 'danger' ? cancelBtn.value : confirmBtn.value)?.focus()
  } else {
    document.removeEventListener('keydown', onKey)
  }
})
onBeforeUnmount(() => document.removeEventListener('keydown', onKey))
</script>

<template>
  <Teleport to="body">
    <div
      v-if="confirmState.open"
      class="v3-modal-backdrop cfd-backdrop"
      @click.self="settleConfirm(false)"
    >
      <div
        class="v3-modal cfd"
        role="alertdialog"
        aria-modal="true"
        aria-labelledby="cfd-title"
        aria-describedby="cfd-msg"
      >
        <div class="cfd-body">
          <div class="cfd-icon" :class="`cfd-${confirmState.tone}`">
            <Trash2 v-if="confirmState.tone === 'danger'" :size="20" />
            <AlertTriangle v-else-if="confirmState.tone === 'warning'" :size="20" />
            <Info v-else :size="20" />
          </div>
          <div class="cfd-text">
            <h3 id="cfd-title" class="cfd-title">{{ confirmState.title }}</h3>
            <p v-if="confirmState.message" id="cfd-msg" class="cfd-msg">{{ confirmState.message }}</p>
            <ul v-if="confirmState.details.length" class="cfd-details">
              <li v-for="(d, i) in confirmState.details" :key="i">{{ d }}</li>
            </ul>
          </div>
        </div>
        <div class="v3-modal-foot cfd-foot">
          <button ref="cancelBtn" class="v3-btn" type="button" @click="settleConfirm(false)">
            {{ confirmState.cancelText }}
          </button>
          <button
            ref="confirmBtn"
            class="v3-btn"
            :class="confirmState.tone === 'danger' ? 'cfd-btn-danger' : 'v3-btn-primary'"
            type="button"
            @click="settleConfirm(true)"
          >
            {{ confirmState.confirmText }}
          </button>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.cfd-backdrop { z-index: 1000; }
.cfd { max-width: 460px; }
.cfd-body { display: flex; gap: 14px; padding: 20px 20px 6px; }
.cfd-icon {
  flex: none; width: 40px; height: 40px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
}
.cfd-danger { background: #fef2f2; color: #dc2626; }
.cfd-warning { background: #fffbeb; color: #d97706; }
.cfd-info { background: var(--v3-green-soft, #e8f5ee); color: var(--v3-green, #16794c); }
.cfd-text { min-width: 0; }
.cfd-title { margin: 2px 0 6px; font-size: 15.5px; font-weight: 700; color: var(--v3-text, #0f172a); text-transform: none; letter-spacing: normal; }
.cfd-msg { margin: 0; font-size: 13.5px; line-height: 1.5; color: var(--v3-text-secondary, #475569); }
.cfd-details { margin: 8px 0 0; padding-left: 18px; font-size: 13px; color: var(--v3-text, #0f172a); line-height: 1.6; }
.cfd-foot { justify-content: flex-end; gap: 8px; }
.cfd-btn-danger { background: #dc2626; border-color: #dc2626; color: #fff; }
.cfd-btn-danger:hover { background: #b91c1c; border-color: #b91c1c; }
</style>
