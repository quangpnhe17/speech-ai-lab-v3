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
