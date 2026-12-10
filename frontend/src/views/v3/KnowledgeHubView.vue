<script setup lang="ts">
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { GraduationCap, BookOpen } from 'lucide-vue-next'
import DocsShell from '../../components/docs/DocsShell.vue'

const route = useRoute()
const router = useRouter()
const section = ref<'knowledge' | 'guide'>(route.query.section === 'guide' ? 'guide' : 'knowledge')

watch(() => route.query.section, (s) => {
  section.value = s === 'guide' ? 'guide' : 'knowledge'
})

function switchSection(s: 'knowledge' | 'guide') {
  section.value = s
  router.replace({ path: '/knowledge', query: s === 'guide' ? { section: 'guide' } : {} })
}
</script>

<template>
  <div class="v3-page" style="padding-bottom:16px;">
    <div class="v3-page-head" style="margin-bottom:10px;">
      <div>
        <h1 class="v3-page-title">Kiến thức AI & Hướng dẫn sử dụng</h1>
        <p class="v3-page-sub">Trung tâm tài liệu nghiên cứu Speech-to-Text song ngữ Việt – Anh và hướng dẫn vận hành Speech AI Lab V3.</p>
      </div>
    </div>

    <div class="v3-tabs">
      <button class="v3-tab" :class="{ active: section === 'knowledge' }" @click="switchSection('knowledge')">
        <GraduationCap :size="15" /> Kiến thức AI (13 chuyên đề)
      </button>
      <button class="v3-tab" :class="{ active: section === 'guide' }" @click="switchSection('guide')">
        <BookOpen :size="15" /> Hướng dẫn sử dụng hệ thống
      </button>
    </div>

    <div class="v3-card" style="padding:0; overflow:hidden;">
      <DocsShell :key="section" :module="section" :tools="route.path === '/knowledge/tools'" />
    </div>
  </div>
</template>
