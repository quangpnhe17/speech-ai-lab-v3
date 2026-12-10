<script setup lang="ts">
// Documentation layout shared by the User Guide and the AI Knowledge Center:
// left = search + categories, centre = article, right = on-page table of contents.
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { Search, ChevronRight, ChevronLeft, ExternalLink, FileCode2, Calculator, ListTree, BookOpen, GraduationCap, X, PlayCircle, History } from 'lucide-vue-next'
import DocArticle from './DocArticle.vue'
import KnowledgeCalculator from '@/components/knowledge/KnowledgeCalculator.vue'
import { articlesOf, findArticle, search, CATEGORIES, type DocModule, type Loc, type Article } from '@/docs/content'
import { renderMarkdown, type Level } from '@/docs/markdown'

const props = defineProps<{ module: DocModule; tools?: boolean }>()
const route = useRoute()
const router = useRouter()
const { t, locale } = useI18n()
const loc = computed(() => locale.value as Loc)
const base = computed(() => `/${props.module}`)

const all = computed(() => articlesOf(props.module))
const slug = computed(() => (route.params.slug as string) || '')
const article = computed<Article | undefined>(() => (slug.value ? findArticle(props.module, slug.value) : undefined))
const notFound = computed(() => !!slug.value && !article.value && !props.tools)
const byCategory = computed(() => CATEGORIES[props.module].map((c) => ({ key: c, items: all.value.filter((a) => a.category === c) })).filter((g) => g.items.length))

// reading level (knowledge only)
const level = ref<Level>((localStorage.getItem('kc.level') as Level) || 'basic')
watch(level, (v) => localStorage.setItem('kc.level', v))
const effectiveLevel = computed<Level>(() => (props.module === 'knowledge' ? level.value : 'technical'))

const labels = computed(() => ({
  basic: t('docs.level.basic'), technical: t('docs.level.technical'),
  note: t('docs.callout.note'), tip: t('docs.callout.tip'), warning: t('docs.callout.warning'),
  vendor: t('docs.callout.vendor'), project: t('docs.callout.project'), unverified: t('docs.callout.unverified'),
}))
const rendered = computed(() => {
  const a = article.value
  if (!a) return null
  return renderMarkdown(a.body[loc.value] || a.body.en, { level: effectiveLevel.value, citations: a.sources.map((s) => s.id), labels: labels.value })
})
const renderKey = computed(() => `${props.module}:${slug.value}:${loc.value}:${effectiveLevel.value}`)
const missingTranslation = computed(() => !!article.value && !article.value.body[loc.value])
const readingMin = computed(() => {
  const words = (article.value?.body[loc.value] || '').split(/\s+/).length
  return Math.max(1, Math.round(words / 230))
})

// prev / next
const idx = computed(() => all.value.findIndex((a) => a.slug === slug.value))
const prev = computed(() => (idx.value > 0 ? all.value[idx.value - 1] : null))
const next = computed(() => (idx.value >= 0 && idx.value < all.value.length - 1 ? all.value[idx.value + 1] : null))
const related = computed(() => (article.value?.related || []).map((s) => findArticle(props.module, s)).filter(Boolean) as Article[])

// search
const q = ref('')
const hits = computed(() => (q.value.trim().length >= 2 ? search(props.module, loc.value, q.value) : []))
function openHit(h: { article: Article; sectionId: string }) {
  q.value = ''
  navOpen.value = false
  router.push({ path: `${base.value}/${h.article.slug}`, hash: h.sectionId ? `#${h.sectionId}` : '' })
}

// collapsed categories
const collapsedCats = ref<Record<string, boolean>>({})

// TOC + active section
const activeId = ref('')
const tocOpen = ref(false)
function onScroll() {
  const hs = rendered.value?.headings || []
  let cur = ''
  for (const h of hs) {
    const el = document.getElementById(h.id)
    if (el && el.getBoundingClientRect().top < 110) cur = h.id
  }
  activeId.value = cur
  saveReading()
}
let saveTimer: number | undefined
function saveReading() {
  if (!article.value) return
  window.clearTimeout(saveTimer)
  saveTimer = window.setTimeout(() => {
    localStorage.setItem(`docs.lastRead.${props.module}`, JSON.stringify({ slug: article.value!.slug, y: Math.round(window.scrollY), section: activeId.value }))
  }, 400)
}
const lastRead = ref<{ slug: string; y: number; section?: string } | null>(null)
function loadLastRead() {
  try {
    lastRead.value = JSON.parse(localStorage.getItem(`docs.lastRead.${props.module}`) || 'null')
  } catch {
    lastRead.value = null
  }
}
const lastReadArticle = computed(() => (lastRead.value ? findArticle(props.module, lastRead.value.slug) : undefined))

function scrollToHash(retryWithTechnical = true) {
  const id = decodeURIComponent(route.hash.slice(1))
  if (!id) return
  const el = document.getElementById(id)
  if (el) {
    const y = el.getBoundingClientRect().top + window.scrollY - 70
    window.scrollTo({ top: y, behavior: 'smooth' })
    activeId.value = id
  } else if (retryWithTechnical && props.module === 'knowledge' && level.value === 'basic') {
    level.value = 'technical' // the section exists only at the technical level
  }
}
function onRendered() {
  if (route.hash) nextTick(() => scrollToHash())
  onScroll()
}
watch(() => route.hash, (h) => h && scrollToHash())
watch(() => route.fullPath, () => { navOpen.value = false; tocOpen.value = false })
onMounted(() => {
  window.addEventListener('scroll', onScroll, { passive: true })
  loadLastRead()
})
onBeforeUnmount(() => window.removeEventListener('scroll', onScroll))

const navOpen = ref(false)
const isHttps = (u: string) => /^https:\/\//i.test(u)
const titleOf = (a: Article) => a.title[loc.value] || a.title.en
const descOf = (a: Article) => a.description[loc.value] || a.description.en
const chapterNo = (a: Article) => String(a.order).padStart(2, '0')
const TOOLS = ['model-memory', 'audio-size', 'rtf', 'wer-cer', 'concurrency', 'cost']
</script>

<template>
  <div class="docs" :class="module">
    <!-- left: search + categories -->
    <aside class="dnav" :class="{ open: navOpen }" :aria-label="t(`docs.${module}.navLabel`)">
      <div class="dnav-head">
        <router-link :to="base" class="dnav-title"><component :is="module === 'knowledge' ? GraduationCap : BookOpen" :size="16" aria-hidden="true" />{{ t(`docs.${module}.title`) }}</router-link>
        <button class="dnav-close" type="button" @click="navOpen = false" :aria-label="t('common.close')"><X :size="16" /></button>
      </div>
      <div class="dsearch">
        <Search :size="14" class="dsearch-icon" aria-hidden="true" />
        <input v-model="q" type="search" :placeholder="t(`docs.${module}.searchPh`)" :aria-label="t('common.search')" data-testid="docs-search" />
      </div>
      <div v-if="q.trim().length >= 2" class="hits" data-testid="docs-hits" role="list">
        <div class="muted hits-count">{{ t('docs.results', { n: hits.length }) }}</div>
        <button v-for="(h, i) in hits" :key="i" type="button" class="hit" role="listitem" @click="openHit(h)">
          <span class="hit-title">{{ titleOf(h.article) }}<template v-if="h.sectionTitle"> › {{ h.sectionTitle }}</template></span>
          <span class="hit-snip">{{ h.snippet }}</span>
        </button>
        <div v-if="!hits.length" class="muted" style="padding: 8px 4px">{{ t('docs.noResults') }}</div>
      </div>
      <nav v-else class="cats">
        <div v-for="g in byCategory" :key="g.key" class="cat">
          <button type="button" class="cat-head" @click="collapsedCats[g.key] = !collapsedCats[g.key]" :aria-expanded="!collapsedCats[g.key]">
            <ChevronRight :size="14" class="chev" :class="{ open: !collapsedCats[g.key] }" aria-hidden="true" />{{ t(`docs.categories.${g.key}`) }}
          </button>
          <div v-show="!collapsedCats[g.key]" class="cat-items">
            <router-link v-for="a in g.items" :key="a.slug" :to="`${base}/${a.slug}`" class="art" :class="{ active: a.slug === slug }" :aria-current="a.slug === slug ? 'page' : undefined">
              <span v-if="module === 'knowledge'" class="num">{{ chapterNo(a) }}</span>{{ titleOf(a) }}
            </router-link>
          </div>
        </div>
        <div v-if="module === 'knowledge'" class="cat">
          <router-link to="/knowledge/tools" class="art tools-link" :class="{ active: tools }"><Calculator :size="14" aria-hidden="true" />{{ t('docs.tools.title') }}</router-link>
        </div>
        <div class="cat cross">
          <router-link v-if="module === 'knowledge'" to="/guide" class="art"><BookOpen :size="14" aria-hidden="true" />{{ t('nav.guide') }}</router-link>
          <router-link v-else to="/knowledge" class="art"><GraduationCap :size="14" aria-hidden="true" />{{ t('nav.knowledge') }}</router-link>
        </div>
      </nav>
    </aside>
    <div v-if="navOpen" class="dnav-scrim" @click="navOpen = false" />

    <!-- centre -->
    <div class="dmain">
      <div class="mobile-bar">
        <button type="button" class="mb-btn" @click="navOpen = true"><ListTree :size="15" aria-hidden="true" />{{ t('docs.contents') }}</button>
      </div>

      <!-- tools page -->
      <article v-if="tools" class="doc" data-testid="docs-tools">
        <nav class="dcrumb" :aria-label="t('nav.breadcrumb')"><router-link :to="base">{{ t(`docs.${module}.title`) }}</router-link><ChevronRight :size="13" aria-hidden="true" /><span>{{ t('docs.tools.title') }}</span></nav>
        <h1>{{ t('docs.tools.title') }}</h1>
        <p class="lead">{{ t('docs.tools.intro') }}</p>
        <KnowledgeCalculator v-for="n in TOOLS" :key="n" :name="n" />
      </article>

      <!-- index -->
      <article v-else-if="!slug" class="doc index" data-testid="docs-index">
        <h1>{{ t(`docs.${module}.title`) }}</h1>
        <p class="lead">{{ t(`docs.${module}.intro`) }}</p>
        <div v-if="module === 'knowledge'" class="levels-intro">
          <div><b>{{ t('docs.level.basic') }}</b> — {{ t('docs.level.basicHint') }}</div>
          <div><b>{{ t('docs.level.technical') }}</b> — {{ t('docs.level.technicalHint') }}</div>
        </div>
        <router-link v-if="lastReadArticle" :to="{ path: `${base}/${lastReadArticle.slug}`, hash: lastRead?.section ? `#${lastRead.section}` : '' }" class="continue" data-testid="continue-reading">
          <History :size="16" aria-hidden="true" /><span>{{ t('docs.continueReading') }}: <b>{{ titleOf(lastReadArticle) }}</b></span>
        </router-link>
        <section v-for="g in byCategory" :key="g.key" class="idx-cat">
          <h2>{{ t(`docs.categories.${g.key}`) }}</h2>
          <p class="muted cat-desc">{{ t(`docs.categoryDesc.${g.key}`) }}</p>
          <ul class="idx-list">
            <li v-for="a in g.items" :key="a.slug">
              <router-link :to="`${base}/${a.slug}`">
                <span v-if="module === 'knowledge'" class="num">{{ t('docs.chapter', { n: chapterNo(a) }) }}</span>
                <span class="idx-title">{{ titleOf(a) }}</span>
                <span class="idx-desc">{{ descOf(a) }}</span>
              </router-link>
            </li>
          </ul>
        </section>
        <section v-if="module === 'knowledge'" class="idx-cat">
          <h2>{{ t('docs.tools.title') }}</h2>
          <p class="muted cat-desc">{{ t('docs.tools.intro') }}</p>
          <router-link to="/knowledge/tools" class="continue"><Calculator :size="16" aria-hidden="true" />{{ t('docs.tools.open') }}</router-link>
        </section>
      </article>

      <div v-else-if="notFound" class="doc"><h1>{{ t('docs.notFound') }}</h1><router-link :to="base">{{ t('docs.backToIndex') }}</router-link></div>

      <!-- article -->
      <article v-else-if="article && rendered" class="doc" data-testid="docs-article" :data-slug="article.slug">
        <nav class="dcrumb" :aria-label="t('nav.breadcrumb')">
          <router-link :to="base">{{ t(`docs.${module}.title`) }}</router-link><ChevronRight :size="13" aria-hidden="true" />
          <span>{{ t(`docs.categories.${article.category}`) }}</span>
        </nav>
        <div v-if="module === 'knowledge'" class="chapter-no">{{ t('docs.chapter', { n: chapterNo(article) }) }}</div>
        <h1>{{ titleOf(article) }}</h1>
        <p class="lead">{{ descOf(article) }}</p>
        <div class="meta-row">
          <span class="muted">{{ t('docs.readingTime', { n: readingMin }) }}</span>
          <span v-if="article.lastVerified" class="muted">· {{ t('docs.lastVerified', { d: article.lastVerified }) }}</span>
          <span class="spacer" />
          <div v-if="module === 'knowledge'" class="level-switch" role="group" :aria-label="t('docs.level.label')" data-testid="level-switch">
            <button type="button" :class="{ on: level === 'basic' }" :aria-pressed="level === 'basic'" @click="level = 'basic'" data-testid="level-basic">{{ t('docs.level.basic') }}</button>
            <button type="button" :class="{ on: level === 'technical' }" :aria-pressed="level === 'technical'" @click="level = 'technical'" data-testid="level-technical">{{ t('docs.level.technical') }}</button>
          </div>
        </div>
        <div v-if="missingTranslation" class="inline-note warn">{{ t('docs.missingTranslation') }}</div>
        <details v-if="rendered.headings.length" class="toc-mobile" :open="tocOpen">
          <summary>{{ t('docs.onThisPage') }}</summary>
          <a v-for="h in rendered.headings" :key="h.id" :href="`#${h.id}`" :class="`l${h.level}`" @click.prevent="router.replace({ hash: `#${h.id}` })">{{ h.text }}</a>
        </details>

        <DocArticle :segments="rendered.segments" :render-key="renderKey" @rendered="onRendered" />

        <section v-if="article.features.length" class="try">
          <h2 id="try-it">{{ t('docs.tryIt') }}</h2>
          <div class="row">
            <router-link v-for="f in article.features" :key="f.to" :to="f.to" class="try-btn"><PlayCircle :size="15" aria-hidden="true" />{{ f.label[loc] || f.label.en }}</router-link>
          </div>
        </section>
        <section v-if="related.length" class="related">
          <h2 id="related">{{ t('docs.related') }}</h2>
          <ul><li v-for="r in related" :key="r.slug"><router-link :to="`${base}/${r.slug}`">{{ titleOf(r) }}</router-link><span class="muted"> — {{ descOf(r) }}</span></li></ul>
        </section>
        <section v-if="article.sources.length" class="refs" data-testid="docs-references">
          <h2 id="references">{{ t('docs.references') }}</h2>
          <ol>
            <li v-for="s in article.sources" :key="s.id" :id="`ref-${s.id}`">
              <a v-if="isHttps(s.url)" :href="s.url" target="_blank" rel="noopener noreferrer" class="ref-title">{{ s.title }}<ExternalLink :size="12" aria-hidden="true" /></a>
              <span v-else class="ref-title">{{ s.title }}</span>
              <span v-if="s.publisher" class="muted"> — {{ s.publisher }}</span>
              <div class="ref-meta">
                <span v-if="s.type" class="ref-type">{{ t(`docs.sourceTypes.${s.type}`) }}</span>
                <span v-if="!isHttps(s.url)" class="mono"><FileCode2 :size="12" aria-hidden="true" /> {{ s.url }}</span>
                <span v-else class="mono url">{{ s.url }}</span>
                <span v-if="s.verified" class="muted">{{ t('docs.verifiedOn', { d: s.verified }) }}</span>
              </div>
            </li>
          </ol>
        </section>
        <nav class="pn" :aria-label="t('docs.prevNext')">
          <router-link v-if="prev" :to="`${base}/${prev.slug}`" class="pn-link prev" data-testid="docs-prev"><ChevronLeft :size="16" aria-hidden="true" /><span><small>{{ t('docs.previous') }}</small>{{ titleOf(prev) }}</span></router-link>
          <span v-else />
          <router-link v-if="next" :to="`${base}/${next.slug}`" class="pn-link next" data-testid="docs-next"><span><small>{{ t('docs.next') }}</small>{{ titleOf(next) }}</span><ChevronRight :size="16" aria-hidden="true" /></router-link>
        </nav>
      </article>
    </div>

    <!-- right: table of contents -->
    <aside class="dtoc" v-if="article && rendered && rendered.headings.length" :aria-label="t('docs.onThisPage')">
      <div class="toc-title">{{ t('docs.onThisPage') }}</div>
      <a v-for="h in rendered.headings" :key="h.id" :href="`#${h.id}`" :class="[`l${h.level}`, { active: activeId === h.id }]" @click.prevent="router.replace({ hash: `#${h.id}` })">{{ h.text }}</a>
      <a href="#references" v-if="article.sources.length" class="l2" @click.prevent="router.replace({ hash: '#references' })">{{ t('docs.references') }}</a>
    </aside>
  </div>
</template>

<style scoped>
.docs { display: grid; grid-template-columns: 264px minmax(0, 1fr) 220px; align-items: start; min-height: calc(100vh - 52px); }
.dnav { position: sticky; top: 52px; height: calc(100vh - 52px); overflow-y: auto; border-right: 1px solid var(--border); background: var(--panel); padding: 14px 12px 24px; }
.dnav-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.dnav-title { display: flex; align-items: center; gap: 8px; font-weight: 600; font-size: 14px; color: var(--text); text-decoration: none; }
.dnav-close { display: none; border: 0; background: none; cursor: pointer; padding: 4px; }
.dsearch { position: relative; margin-bottom: 12px; }
.dsearch input { width: 100%; padding: 7px 10px 7px 30px; border: 1px solid var(--border-strong); border-radius: 6px; font: inherit; font-size: 13px; background: var(--panel); }
.dsearch input:focus { outline: 2px solid var(--el-color-primary); outline-offset: -1px; border-color: transparent; }
.dsearch-icon { position: absolute; left: 10px; top: 9px; color: var(--muted); }
.hits { display: flex; flex-direction: column; gap: 2px; }
.hits-count { padding: 0 4px 4px; }
.hit { text-align: left; border: 0; background: none; padding: 7px 8px; border-radius: 6px; cursor: pointer; display: flex; flex-direction: column; gap: 2px; font: inherit; }
.hit:hover, .hit:focus-visible { background: var(--hover); }
.hit-title { font-size: 13px; font-weight: 500; color: var(--text); }
.hit-snip { font-size: 12px; color: var(--muted); line-height: 1.45; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.cats { display: flex; flex-direction: column; gap: 6px; }
.cat-head { display: flex; align-items: center; gap: 4px; width: 100%; border: 0; background: none; font: inherit; font-size: 11.5px; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); padding: 6px 4px; cursor: pointer; text-align: left; }
.chev { transition: transform .15s; } .chev.open { transform: rotate(90deg); }
.cat-items { display: flex; flex-direction: column; gap: 1px; }
.art { display: flex; align-items: baseline; gap: 8px; padding: 6px 8px; border-radius: 6px; font-size: 13.5px; color: var(--text-2); text-decoration: none; line-height: 1.4; }
.art:hover { background: var(--hover); color: var(--text); }
.art.active { background: var(--active-bg); color: var(--el-color-primary); font-weight: 500; }
.art .num { font-size: 11.5px; color: var(--muted); font-variant-numeric: tabular-nums; }
.tools-link, .cross .art { align-items: center; }
.cross { border-top: 1px solid var(--border); padding-top: 8px; margin-top: 4px; }
.dmain { min-width: 0; padding: 28px 40px 64px; }
.mobile-bar { display: none; }
.doc { max-width: 780px; margin: 0 auto; }
.dcrumb { display: flex; align-items: center; gap: 4px; font-size: 13px; color: var(--muted); margin-bottom: 10px; }
.dcrumb a { color: var(--muted); text-decoration: none; } .dcrumb a:hover { color: var(--text); text-decoration: underline; }
.chapter-no { font-size: 12.5px; font-weight: 600; color: var(--el-color-primary); letter-spacing: .03em; margin-bottom: 4px; }
.doc h1 { font-size: 28px; line-height: 1.25; margin: 0 0 8px; letter-spacing: -.01em; }
.lead { font-size: 16.5px; color: var(--text-2); margin: 0 0 14px; line-height: 1.6; }
.meta-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; padding-bottom: 14px; margin-bottom: 8px; border-bottom: 1px solid var(--border); }
.level-switch { display: inline-flex; border: 1px solid var(--border-strong); border-radius: 6px; overflow: hidden; }
.level-switch button { border: 0; background: var(--panel); padding: 5px 12px; font: inherit; font-size: 13px; color: var(--text-2); cursor: pointer; }
.level-switch button + button { border-left: 1px solid var(--border-strong); }
.level-switch button.on { background: var(--el-color-primary); color: #fff; }
.toc-mobile { display: none; }
.try, .related, .refs { margin-top: 40px; }
.try h2, .related h2, .refs h2 { font-size: 20px; margin: 0 0 12px; padding-top: 16px; border-top: 1px solid var(--border); }
.try-btn { display: inline-flex; align-items: center; gap: 6px; padding: 7px 12px; border: 1px solid var(--border-strong); border-radius: 6px; text-decoration: none; color: var(--text); font-size: 14px; background: var(--panel); }
.try-btn:hover { border-color: var(--el-color-primary); color: var(--el-color-primary); }
.related ul { padding-left: 20px; margin: 0; line-height: 1.8; font-size: 15px; }
.refs ol { padding-left: 24px; margin: 0; font-size: 14px; line-height: 1.55; }
.refs li { margin-bottom: 10px; scroll-margin-top: 80px; }
.refs li:target { background: #fffbeb; }
.ref-title { font-weight: 500; display: inline-flex; align-items: center; gap: 4px; }
.ref-meta { display: flex; flex-wrap: wrap; gap: 4px 10px; font-size: 12px; margin-top: 2px; align-items: center; }
.ref-type { padding: 0 6px; border: 1px solid var(--border); border-radius: 4px; color: var(--muted); }
.url { color: var(--muted); word-break: break-all; }
.pn { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; margin-top: 40px; }
.pn-link { display: flex; align-items: center; gap: 10px; padding: 12px 14px; border: 1px solid var(--border); border-radius: 8px; text-decoration: none; color: var(--text); font-weight: 500; font-size: 14.5px; background: var(--panel); }
.pn-link:hover { border-color: var(--el-color-primary); }
.pn-link small { display: block; color: var(--muted); font-weight: 400; font-size: 12px; }
.pn-link.next { justify-content: flex-end; text-align: right; grid-column: 2; }
.dtoc { position: sticky; top: 52px; max-height: calc(100vh - 52px); overflow-y: auto; padding: 28px 16px 24px 8px; display: flex; flex-direction: column; gap: 2px; }
.toc-title { font-size: 11.5px; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); margin-bottom: 6px; }
.dtoc a { font-size: 12.5px; color: var(--muted); text-decoration: none; padding: 3px 8px; border-left: 2px solid transparent; line-height: 1.4; }
.dtoc a.l3 { padding-left: 18px; }
.dtoc a:hover { color: var(--text); }
.dtoc a.active { color: var(--el-color-primary); border-left-color: var(--el-color-primary); font-weight: 500; }
/* index */
.levels-intro { display: grid; gap: 4px; font-size: 14px; color: var(--text-2); padding: 12px 14px; background: var(--panel); border: 1px solid var(--border); border-radius: 8px; margin-bottom: 16px; }
.continue { display: inline-flex; align-items: center; gap: 8px; padding: 9px 14px; border: 1px solid var(--border-strong); border-radius: 8px; color: var(--text); text-decoration: none; background: var(--panel); font-size: 14px; margin-bottom: 8px; }
.continue:hover { border-color: var(--el-color-primary); }
.idx-cat { margin-top: 28px; }
.idx-cat h2 { font-size: 18px; margin-bottom: 2px; }
.cat-desc { margin: 0 0 10px; font-size: 13.5px; }
.idx-list { list-style: none; padding: 0; margin: 0; border: 1px solid var(--border); border-radius: 8px; background: var(--panel); overflow: hidden; }
.idx-list li + li { border-top: 1px solid var(--border); }
.idx-list a { display: grid; grid-template-columns: auto 1fr; column-gap: 12px; padding: 12px 14px; text-decoration: none; color: var(--text); }
.idx-list a:hover { background: var(--hover); }
.idx-list .num { grid-row: span 2; font-size: 12px; font-weight: 600; color: var(--el-color-primary); white-space: nowrap; padding-top: 2px; }
.idx-title { font-weight: 600; font-size: 15px; }
.idx-desc { font-size: 13.5px; color: var(--muted); grid-column: 2; }
.guide .idx-list a { grid-template-columns: 1fr; }
.guide .idx-desc { grid-column: 1; }
@media (max-width: 1280px) {
  .docs { grid-template-columns: 248px minmax(0, 1fr); }
  .dtoc { display: none; }
  .toc-mobile { display: block; margin: 8px 0 16px; border: 1px solid var(--border); border-radius: 8px; padding: 8px 12px; background: var(--panel); font-size: 13.5px; }
  .toc-mobile summary { cursor: pointer; font-weight: 600; }
  .toc-mobile a { display: block; padding: 3px 0; color: var(--text-2); text-decoration: none; }
  .toc-mobile a.l3 { padding-left: 14px; }
}
@media (max-width: 900px) {
  .docs { grid-template-columns: minmax(0, 1fr); }
  .dnav { position: fixed; left: 0; top: 0; height: 100vh; width: 290px; z-index: 40; transform: translateX(-100%); transition: transform .2s ease; }
  .dnav.open { transform: none; }
  .dnav-close { display: flex; }
  .dnav-scrim { position: fixed; inset: 0; background: rgba(15, 23, 42, .25); z-index: 35; }
  .mobile-bar { display: flex; margin-bottom: 12px; }
  .mb-btn { display: inline-flex; align-items: center; gap: 6px; border: 1px solid var(--border-strong); background: var(--panel); border-radius: 6px; padding: 6px 10px; font: inherit; font-size: 13px; cursor: pointer; }
  .dmain { padding: 16px 14px 48px; }
  .doc h1 { font-size: 23px; }
  .pn { grid-template-columns: 1fr; }
  .pn-link.next { grid-column: 1; }
}
</style>

<style>
/* article typography (unscoped: applies to v-html content) */
.doc-body { font-size: 16px; line-height: 1.72; color: var(--text); overflow-wrap: break-word; }
.doc-body h2 { font-size: 22px; line-height: 1.3; margin: 40px 0 12px; padding-top: 4px; scroll-margin-top: 72px; letter-spacing: -.005em; }
.doc-body h3 { font-size: 17.5px; line-height: 1.35; margin: 28px 0 8px; color: var(--text); text-transform: none; letter-spacing: 0; font-weight: 600; scroll-margin-top: 72px; }
.doc-body h4 { font-size: 15.5px; margin: 20px 0 6px; }
.doc-body p { margin: 0 0 14px; }
.doc-body ul, .doc-body ol { margin: 0 0 14px; padding-left: 24px; }
.doc-body li { margin: 4px 0; }
.doc-body a { text-underline-offset: 2px; }
.doc-body a.ext::after { content: '↗'; font-size: 11px; margin-left: 2px; }
.doc-body .h-anchor { margin-left: 8px; color: var(--border-strong); text-decoration: none; font-weight: 400; opacity: 0; }
.doc-body h2:hover .h-anchor, .doc-body h3:hover .h-anchor, .doc-body .h-anchor:focus { opacity: 1; }
.doc-body code { font-family: ui-monospace, 'Cascadia Mono', Consolas, monospace; font-size: .88em; background: #f2f4f7; padding: 1px 5px; border-radius: 4px; }
.doc-body .code-block { position: relative; margin: 0 0 16px; }
.doc-body .code-block pre { margin: 0; padding: 14px 16px; background: #0f172a; color: #e2e8f0; border-radius: 8px; overflow-x: auto; font-size: 13px; line-height: 1.6; }
.doc-body .code-block pre code { background: none; padding: 0; color: inherit; font-size: inherit; }
.doc-body .copy-code { position: absolute; top: 8px; right: 8px; border: 1px solid #334155; background: #1e293b; color: #cbd5e1; font-size: 11.5px; padding: 2px 8px; border-radius: 4px; cursor: pointer; opacity: .85; }
.doc-body .copy-code:hover { opacity: 1; color: #fff; }
.doc-body .hljs-keyword, .doc-body .hljs-built_in { color: #93c5fd; }
.doc-body .hljs-string { color: #86efac; }
.doc-body .hljs-number, .doc-body .hljs-literal { color: #fca5a5; }
.doc-body .hljs-comment { color: #94a3b8; font-style: italic; }
.doc-body .hljs-title, .doc-body .hljs-title.function_ { color: #fde68a; }
.doc-body .hljs-attr, .doc-body .hljs-variable, .doc-body .hljs-params { color: #c4b5fd; }
.doc-body .table-wrap { overflow-x: auto; margin: 0 0 18px; border: 1px solid var(--border); border-radius: 8px; }
.doc-body table { border-collapse: collapse; width: 100%; font-size: 14px; line-height: 1.5; }
.doc-body th, .doc-body td { padding: 8px 12px; border-bottom: 1px solid var(--border); text-align: left; vertical-align: top; }
.doc-body th { background: #f8fafc; font-weight: 600; white-space: nowrap; }
.doc-body tr:last-child td { border-bottom: 0; }
.doc-body blockquote { margin: 0 0 14px; padding: 4px 16px; border-left: 3px solid var(--border-strong); color: var(--text-2); }
.doc-body .callout { margin: 18px 0; padding: 12px 16px; border-radius: 8px; border: 1px solid var(--border); border-left-width: 4px; background: #f8fafc; font-size: 15px; }
.doc-body .callout > .callout-body > :last-child { margin-bottom: 0; }
.doc-body .callout-title { font-weight: 600; font-size: 13px; margin-bottom: 4px; text-transform: none; }
.doc-body .callout-note { border-left-color: #64748b; }
.doc-body .callout-tip { border-left-color: #15803d; background: #f0fdf4; }
.doc-body .callout-warning { border-left-color: #b45309; background: #fffbeb; }
.doc-body .callout-vendor { border-left-color: #2563eb; background: #eff6ff; }
.doc-body .callout-vendor .callout-title { color: #1d4ed8; }
.doc-body .callout-project { border-left-color: #0f766e; background: #f0fdfa; }
.doc-body .callout-project .callout-title { color: #0f766e; }
.doc-body .callout-unverified { border-left-color: #9333ea; background: #faf5ff; }
.doc-body .callout-unverified .callout-title { color: #7e22ce; }
.doc-body .lvl { position: relative; }
.doc-body .lvl-badge { display: none; }
.doc-body .lvl-technical { border-left: 2px solid #c7d2fe; padding-left: 16px; margin: 0 0 16px; }
.doc-body .lvl-technical > .lvl-badge { display: inline-block; font-size: 11px; font-weight: 600; color: #4338ca; background: #eef2ff; padding: 0 6px; border-radius: 4px; margin-bottom: 6px; }
.doc-body .cite { font-size: 11px; line-height: 0; margin-left: 1px; }
.doc-body .cite a { text-decoration: none; }
.doc-body .diagram { margin: 18px 0; padding: 14px; border: 1px solid var(--border); border-radius: 8px; background: var(--panel); overflow-x: auto; text-align: center; }
.doc-body .diagram.rendered { cursor: zoom-in; }
.doc-body .diagram svg { max-width: 100%; height: auto; }
.doc-body .diagram .mermaid-src { text-align: left; font-size: 12px; color: var(--muted); white-space: pre-wrap; margin: 0; }
.doc-body .diagram-error { font-size: 12px; color: var(--danger); margin-top: 6px; }
.doc-body .katex-display { overflow-x: auto; overflow-y: hidden; padding: 6px 0; }
.doc-body hr { border: 0; border-top: 1px solid var(--border); margin: 28px 0; }
</style>
