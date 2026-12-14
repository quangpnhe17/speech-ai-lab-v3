import { createRouter, createWebHistory } from 'vue-router'

export interface NavItem {
  path: string
  name: string
  key: string
  label: string
  labelEn: string
  icon: string
}

export interface NavGroup {
  key: string
  label: string
  labelEn: string
  items: NavItem[]
}

/** Focused Sidebar: streamlined for Live Voice & File Upload testing + Models & API Keys. */
export const navGroups: NavGroup[] = [
  {
    key: 'experiment',
    label: 'THỬ NGHIỆM',
    labelEn: 'EXPERIMENTS',
    items: [
      { path: '/experiments', name: 'experiments', key: 'experiments', label: 'Thử nghiệm giọng nói', labelEn: 'Voice & File Lab', icon: 'Mic' },
      { path: '/gemini-script', name: 'gemini-script', key: 'gemini-script', label: 'Bóc băng kịch bản', labelEn: 'Gemini Script Studio', icon: 'Sparkles' },
      { path: '/history', name: 'history', key: 'history', label: 'Lịch sử thử nghiệm', labelEn: 'History', icon: 'History' },
    ],
  },
  {
    key: 'resources',
    label: 'CẤU HÌNH',
    labelEn: 'CONFIGURATION',
    items: [
      { path: '/models', name: 'models', key: 'models', label: 'Mô hình & API Key', labelEn: 'Models & API Keys', icon: 'Settings' },
    ],
  },
]

export const navItems: NavItem[] = navGroups.flatMap((g) => g.items)

export function navOf(path: string): { group: NavGroup; item: NavItem } | null {
  if (path.startsWith('/benchmarks')) {
    return { group: navGroups[0], item: navGroups[0].items[2] }
  }
  for (const group of navGroups) {
    for (const item of group.items) {
      if (item.path === '/' ? path === '/' : path === item.path || path.startsWith(item.path + '/')) {
        return { group, item }
      }
    }
  }
  return null
}

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/experiments' },
    { path: '/dashboard', name: 'dashboard', component: () => import('./views/v3/DashboardView.vue') },
    { path: '/experiments', name: 'experiments', component: () => import('./views/v3/ExperimentsView.vue') },
    { path: '/gemini-script', name: 'gemini-script', component: () => import('./views/v3/GeminiScriptView.vue') },
    { path: '/datasets', name: 'datasets', component: () => import('./views/v3/DatasetsListView.vue') },
    { path: '/datasets/:id', name: 'dataset-detail', component: () => import('./views/v3/DatasetDetailView.vue') },
    { path: '/datasets/:id/benchmark', name: 'dataset-benchmark', component: () => import('./views/v3/BenchmarkWizardView.vue') },
    { path: '/benchmarks/:id', name: 'benchmark-detail', component: () => import('./views/v3/BenchmarkDetailV3View.vue') },
    { path: '/history', name: 'history', component: () => import('./views/v3/HistoryV3View.vue') },
    { path: '/models', name: 'models', component: () => import('./views/v3/ModelsTechView.vue') },
    { path: '/knowledge/tools', name: 'knowledge-tools', component: () => import('./views/v3/KnowledgeHubView.vue') },
    { path: '/knowledge/:slug?', name: 'knowledge', component: () => import('./views/v3/KnowledgeHubView.vue') },

    // Legacy V2/V3-draft redirects
    { path: '/live', redirect: '/experiments' },
    { path: '/file', redirect: { path: '/experiments', query: { tab: 'upload' } } },
    { path: '/benchmark', redirect: '/datasets' },
    { path: '/settings', redirect: '/models' },
    { path: '/guide/:slug?', redirect: (to) => ({ path: '/knowledge', query: { section: 'guide', slug: String(to.params.slug || '') } }) },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior(to, _from, saved) {
    if (saved) return saved
    if (to.hash) return { el: to.hash, top: 72, behavior: 'smooth' }
    return { top: 0 }
  },
})
