<script setup lang="ts">
// Renders sanitized article HTML segments and enhances them after mount: Mermaid diagrams (lazy, strict),
// copy buttons on code blocks, SPA navigation for internal links, click-to-enlarge diagrams.
import { ref, watch, nextTick, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import KnowledgeCalculator from '@/components/knowledge/KnowledgeCalculator.vue'
import type { Segment } from '@/docs/markdown'


const props = defineProps<{ segments: Segment[]; renderKey: string }>()
const emit = defineEmits<{ rendered: [] }>()
const root = ref<HTMLElement>()
const router = useRouter()
const { t } = useI18n()
const zoomSvg = ref<string | null>(null)
let mermaidMod: any = null
let seq = 0

async function enhance() {
  await nextTick()
  const el = root.value
  if (!el) return
  // code blocks: copy button
  el.querySelectorAll<HTMLElement>('.code-block').forEach((blk) => {
    if (blk.querySelector('.copy-code')) return
    const btn = document.createElement('button')
    btn.type = 'button'
    btn.className = 'copy-code'
    btn.textContent = t('docs.copyCode')
    btn.addEventListener('click', async () => {
      const code = blk.querySelector('code')?.textContent || ''
      try {
        await navigator.clipboard.writeText(code)
      } catch {
        /* ignore */
      }
      btn.textContent = t('docs.codeCopied')
      setTimeout(() => (btn.textContent = t('docs.copyCode')), 1500)
    })
    blk.appendChild(btn)
  })
  // diagrams
  const blocks = Array.from(el.querySelectorAll<HTMLElement>('pre.mermaid-src'))
  if (blocks.length) {
    if (!mermaidMod) {
      mermaidMod = (await import('mermaid')).default
      mermaidMod.initialize({ startOnLoad: false, securityLevel: 'strict', theme: 'neutral', fontFamily: 'Inter, Segoe UI, sans-serif', flowchart: { htmlLabels: false } })
    }
    for (const pre of blocks) {
      const src = pre.textContent || ''
      const host = pre.parentElement!
      try {
        const { svg } = await mermaidMod.render(`mmd-${Date.now()}-${seq++}`, src)
        // securityLevel "strict": Mermaid escapes label text and strips scripts/click handlers itself (it uses DOMPurify
        // internally); a second generic pass would remove the label markup inside <foreignObject>.
        host.innerHTML = svg
        host.classList.add('rendered')
        host.setAttribute('role', 'img')
        host.tabIndex = 0
        host.title = t('docs.enlarge')
      } catch {
        host.classList.add('failed')
        const note = document.createElement('div')
        note.className = 'diagram-error'
        note.textContent = t('docs.diagramError')
        host.appendChild(note)
      }
    }
  }
  emit('rendered')
}

function onClick(ev: MouseEvent) {
  const target = ev.target as HTMLElement
  const a = target.closest('a') as HTMLAnchorElement | null
  if (a && a.dataset.internal && !ev.ctrlKey && !ev.metaKey) {
    const href = a.getAttribute('href') || ''
    ev.preventDefault()
    if (href.startsWith('#')) router.replace({ hash: href })
    else router.push(href)
    return
  }
  const diagram = target.closest('.diagram.rendered') as HTMLElement | null
  if (diagram) zoomSvg.value = diagram.innerHTML
}
function onKey(ev: KeyboardEvent) {
  const diagram = (ev.target as HTMLElement).closest?.('.diagram.rendered') as HTMLElement | null
  if (diagram && (ev.key === 'Enter' || ev.key === ' ')) {
    ev.preventDefault()
    zoomSvg.value = diagram.innerHTML
  }
}
onMounted(enhance)
watch(() => props.renderKey, enhance, { flush: 'post' })
</script>

<template>
  <div ref="root" class="doc-body" @click="onClick" @keydown="onKey">
    <template v-for="(s, i) in segments" :key="`${renderKey}-${i}`">
      <div v-if="s.type === 'html'" v-html="s.html" />
      <KnowledgeCalculator v-else :name="s.name" />
    </template>
    <el-dialog :model-value="!!zoomSvg" @update:model-value="zoomSvg = null" width="90%" :title="t('docs.diagram')" append-to-body>
      <div class="zoom" v-html="zoomSvg || ''" />
    </el-dialog>
  </div>
</template>

<style scoped>
.zoom :deep(svg) { width: 100% !important; max-width: none !important; height: auto; }
</style>
