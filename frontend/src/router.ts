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

/** Unified V3 Sidebar (MD §1 & §14): 6 items across 2 sections. Benchmark lives inside Datasets. */
export const navGroups: NavGroup[] = [
  {
    key: 'experiment',
    label: 'THỰC NGHIỆM',
    labelEn: 'EXPERIMENTS',
    items: [
      { path: '/', name: 'dashboard', key: 'overview', label: 'Tổng quan', labelEn: 'Overview', icon: 'LayoutGrid' },
      { path: '/experiments', name: 'experiments', key: 'experiments', label: 'Thử nghiệm nhận diện', labelEn: 'Recognition Lab', icon: 'Mic' },
      { path: '/datasets', name: 'datasets', key: 'datasets', label: 'Bộ dữ liệu', labelEn: 'Datasets', icon: 'Database' },
      { path: '/history', name: 'history', key: 'history', label: 'Lịch sử thử nghiệm', labelEn: 'History', icon: 'History' },
    ],
  },
  {
    key: 'resources',
    label: 'TÀI NGUYÊN',
    labelEn: 'RESOURCES',
    items: [
      { path: '/models', name: 'models', key: 'models', label: 'Mô hình & kỹ thuật', labelEn: 'Models & Tech', icon: 'Settings' },
      { path: '/knowledge', name: 'knowledge', key: 'knowledge', label: 'Kiến thức AI', labelEn: 'AI Knowledge', icon: 'BookOpen' },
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
    { path: '/', name: 'dashboard', component: () => import('./views/v3/DashboardView.vue') },
    { path: '/experiments', name: 'experiments', component: () => import('./views/v3/ExperimentsView.vue') },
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
