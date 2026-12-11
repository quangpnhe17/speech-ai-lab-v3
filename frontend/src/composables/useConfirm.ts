import { reactive } from 'vue'

/**
 * App-wide confirmation dialog (replaces window.confirm). Usage:
 *   if (!(await confirmDialog({ title: 'Xóa bộ dữ liệu?', message: '…', tone: 'danger', confirmText: 'Xóa' }))) return
 * One dialog at a time; a second call while one is open resolves the first as "cancel".
 */
export type ConfirmTone = 'danger' | 'warning' | 'info'

export interface ConfirmOptions {
  title: string
  message?: string
  details?: string[] // optional bullet list (e.g. affected models, cost)
  confirmText?: string
  cancelText?: string
  tone?: ConfirmTone
}

export const confirmState = reactive({
  open: false,
  title: '',
  message: '',
  details: [] as string[],
  confirmText: 'Xác nhận',
  cancelText: 'Hủy',
  tone: 'info' as ConfirmTone,
})

let resolver: ((ok: boolean) => void) | null = null

export function confirmDialog(opts: ConfirmOptions): Promise<boolean> {
  if (resolver) resolver(false)
  Object.assign(confirmState, {
    open: true,
    title: opts.title,
    message: opts.message || '',
    details: opts.details || [],
    confirmText: opts.confirmText || 'Xác nhận',
    cancelText: opts.cancelText || 'Hủy',
    tone: opts.tone || 'info',
  })
  return new Promise<boolean>((resolve) => {
    resolver = resolve
  })
}

export function settleConfirm(ok: boolean) {
  confirmState.open = false
  const r = resolver
  resolver = null
  r?.(ok)
}
