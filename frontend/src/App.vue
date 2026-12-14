<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useI18n } from 'vue-i18n'
import enEl from 'element-plus/es/locale/lang/en'
import viEl from 'element-plus/es/locale/lang/vi'
import {
  AudioWaveform, LayoutGrid, Mic, Database, History, Settings, BookOpen,
  User, RefreshCw, Bell, ChevronRight, Sparkles
} from 'lucide-vue-next'
import { useRouter } from 'vue-router'
import { navGroups, navOf } from './router'
import { v3Api } from './api/v3'
import AudioPlayerBar from './components/v3/AudioPlayerBar.vue'
import ConfirmDialog from './components/v3/ConfirmDialog.vue'
import { useAudioPlayer } from './composables/useAudioPlayer'
import { useAppStore } from './stores/app'

const route = useRoute()
const router = useRouter()
const audioPlayer = useAudioPlayer()
const { locale } = useI18n()
const app = useAppStore()
const elLocale = computed(() => (locale.value === 'en' ? enEl : viEl))
const lastUpdated = ref(formatNow())
let pollTimer: number | null = null

const iconMap: Record<string, any> = {
  LayoutGrid, Mic, Database, History, Settings, BookOpen, Sparkles,
}

const currentNav = computed(() => navOf(route.path))

function formatNow() {
  const d = new Date()
  const dd = String(d.getDate()).padStart(2, '0')
  const mm = String(d.getMonth() + 1).padStart(2, '0')
  const yyyy = d.getFullYear()
  const hh = String(d.getHours()).padStart(2, '0')
  const mi = String(d.getMinutes()).padStart(2, '0')
  return `${dd}/${mm}/${yyyy} ${hh}:${mi}`
}

// Notifications: real benchmark sessions (no fabricated items)
const notifOpen = ref(false)
const userOpen = ref(false)
const recentRuns = ref<any[]>([])
const activeRunCount = computed(() =>
  recentRuns.value.filter((r) => ['queued', 'running', 'paused', 'aggregating'].includes(r.status)).length
)
const statusLabel: Record<string, string> = {
  queued: 'Đang chờ', running: 'Đang chạy', paused: 'Tạm dừng', aggregating: 'Đang tổng hợp',
  completed: 'Hoàn tất', partial: 'Hoàn tất một phần', failed: 'Thất bại', cancelled: 'Đã hủy',
}
async function loadNotifications() {
  try {
    const res = await v3Api.listBenchmarks()
    recentRuns.value = (res.items || []).slice(0, 6)
  } catch {
    // backend offline: the status dot already reports it
  }
}
function openRun(id: string) {
  notifOpen.value = false
  router.push(`/benchmarks/${id}`)
}
function closeMenus(e: MouseEvent) {
  const t = e.target as HTMLElement
  if (!t.closest('.v3-topbar-menu')) {
    notifOpen.value = false
    userOpen.value = false
  }
}

function toggleLocale() {
  locale.value = locale.value === 'vi' ? 'en' : 'vi'
  localStorage.setItem('uiLocale', locale.value)
}

async function refreshHealth() {
  await app.refreshHealth()
  await loadNotifications()
  lastUpdated.value = formatNow()
}

onMounted(() => {
  refreshHealth()
  pollTimer = window.setInterval(refreshHealth, 15000)
  document.addEventListener('click', closeMenus)
})
onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
  document.removeEventListener('click', closeMenus)
})
</script>

<template>
  <el-config-provider :locale="elLocale">
    <div class="v3-shell">
      <!-- Dark Navy Sidebar matching 11 mockups -->
      <aside class="v3-sidebar">
        <div class="v3-brand">
          <div class="v3-brand-logo">
            <AudioWaveform :size="20" />
          </div>
          <div>
            <div class="v3-brand-name">Speech AI Lab</div>
            <div class="v3-brand-sub">Nghiên cứu nhận diện giọng nói</div>
          </div>
        </div>

        <nav class="v3-nav-scroll">
          <div v-for="group in navGroups" :key="group.key" class="v3-nav-group">
            <div class="v3-nav-label">{{ locale === 'en' ? group.labelEn : group.label }}</div>
            <router-link
              v-for="item in group.items"
              :key="item.path"
              :to="item.path"
              class="v3-nav-item"
              :class="{ active: currentNav?.item.path === item.path }"
            >
              <component :is="iconMap[item.icon]" :size="17" />
              <span>{{ locale === 'en' ? item.labelEn : item.label }}</span>
            </router-link>
          </div>
        </nav>

        <div class="v3-sidebar-footer">
          <div class="v3-avatar"><User :size="15" /></div>
          <div>
            <div class="v3-footer-org">Trí Đức AI Research</div>
            <div class="v3-footer-ver">v1.0.0</div>
          </div>
        </div>
      </aside>

      <!-- Main Area -->
      <div class="v3-main">
        <header class="v3-topbar">
          <div class="v3-breadcrumb">
            <span>Speech AI Lab</span>
            <ChevronRight :size="14" />
            <strong>{{ locale === 'en' ? (currentNav?.item.labelEn || 'Overview') : (currentNav?.item.label || 'Tổng quan') }}</strong>
          </div>

          <div class="v3-topbar-right">
            <span class="v3-status-dot" :class="{ offline: !!app.healthError }">
              {{ app.healthError ? 'Mất kết nối Backend' : 'Kết nối ổn định' }}
            </span>
            <span class="v3-topbar-sep"></span>
            <span class="v3-updated-dot">Cập nhật: {{ lastUpdated }}</span>
            <button class="v3-icon-btn" title="Làm mới" @click="refreshHealth">
              <RefreshCw :size="15" />
            </button>
            <div v-if="false" class="v3-topbar-menu">
              <button class="v3-icon-btn v3-bell" title="Thông báo Benchmark" @click.stop="notifOpen = !notifOpen; userOpen = false">
                <Bell :size="19" />
                <span v-if="activeRunCount" class="v3-bell-badge">{{ activeRunCount }}</span>
              </button>
              <div v-if="notifOpen" class="v3-dropdown v3-notif-panel">
                <div class="v3-dropdown-title">Phiên Benchmark gần đây</div>
                <div v-if="!recentRuns.length" class="v3-dropdown-empty">Chưa có phiên Benchmark nào.</div>
                <button v-for="r in recentRuns" :key="r.id" class="v3-notif-item" @click="openRun(r.id)">
                  <strong>{{ r.code }}</strong>
                  <span class="v3-notif-sub">{{ r.dataset_name }} · {{ statusLabel[r.status] || r.status }}</span>
                </button>
              </div>
            </div>
            <div v-if="false" class="v3-topbar-menu">
              <button class="v3-avatar-btn" title="Tài khoản & ngôn ngữ" @click.stop="userOpen = !userOpen; notifOpen = false">
                <User :size="18" />
              </button>
              <div v-if="userOpen" class="v3-dropdown v3-user-panel">
                <div class="v3-dropdown-title">Trí Đức AI Research</div>
                <button class="v3-notif-item" @click="toggleLocale">
                  Ngôn ngữ giao diện: <strong>{{ locale === 'vi' ? 'Tiếng Việt' : 'English' }}</strong>
                </button>
              </div>
            </div>
          </div>
        </header>

        <main style="flex:1;" :style="audioPlayer.active.value ? { paddingBottom: '76px' } : {}">
          <router-view v-slot="{ Component }">
            <keep-alive :include="['ExperimentsView']">
              <component :is="Component" />
            </keep-alive>
          </router-view>
        </main>
        <AudioPlayerBar />
        <ConfirmDialog />
      </div>
    </div>
  </el-config-provider>
</template>
