// Visual type of a status tag. Labels are localized via i18n keys status.<kind>.<status>.
export type TagType = 'success' | 'warning' | 'danger' | 'info' | 'primary'

export function statusType(s?: string | null): TagType {
  switch (s) {
    case 'completed':
    case 'stopped':
    case 'loaded':
    case 'ready':
    case 'configured':
      return 'success'
    case 'running':
    case 'recording':
    case 'loading':
    case 'downloading':
    case 'connecting':
    case 'stopping':
      return 'primary'
    case 'queued':
    case 'paused':
    case 'needs_download':
    case 'interrupted':
    case 'cancelled':
      return 'warning'
    case 'failed':
    case 'error':
    case 'not_configured':
    case 'unavailable':
      return 'danger'
    default:
      return 'info'
  }
}

export const TERMINAL_JOB = ['completed', 'failed', 'cancelled', 'interrupted']

// ---- V3 benchmark runs: Vietnamese label + v3 badge class (shared by every V3 screen)
const BENCHMARK_LABELS: Record<string, string> = {
  queued: 'Đang chờ', running: 'Đang chạy', paused: 'Tạm dừng', aggregating: 'Đang tổng hợp',
  completed: 'Hoàn tất', partial: 'Hoàn tất một phần', failed: 'Thất bại', cancelled: 'Đã hủy',
}

export function benchmarkStatusLabel(s?: string | null): string {
  return (s && BENCHMARK_LABELS[s]) || s || '—'
}

export function benchmarkStatusBadge(s?: string | null): string {
  if (s === 'completed') return 'v3-badge-green'
  if (s === 'failed' || s === 'cancelled') return 'v3-badge-red'
  if (s === 'partial' || s === 'paused') return 'v3-badge-amber'
  return 'v3-badge-gray'
}
