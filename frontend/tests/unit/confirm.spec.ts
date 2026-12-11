import { describe, it, expect, afterEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import ConfirmDialog from '@/components/v3/ConfirmDialog.vue'
import { confirmDialog, confirmState, settleConfirm } from '@/composables/useConfirm'

afterEach(() => {
  if (confirmState.open) settleConfirm(false)
  document.body.innerHTML = ''
})

describe('custom confirm dialog (replaces window.confirm)', () => {
  it('resolves true on confirm and false on cancel', async () => {
    const w = mount(ConfirmDialog, { attachTo: document.body })
    const p1 = confirmDialog({ title: 'Xóa?', message: 'msg', confirmText: 'Xóa', tone: 'danger' })
    await nextTick()
    const dlg = document.querySelector('[role="alertdialog"]')!
    expect(dlg.textContent).toContain('Xóa?')
    ;(Array.from(dlg.querySelectorAll('button')).find((b) => b.textContent!.trim() === 'Xóa') as HTMLButtonElement).click()
    expect(await p1).toBe(true)
    await nextTick()
    expect(document.querySelector('[role="alertdialog"]')).toBeNull()

    const p2 = confirmDialog({ title: 'Tiếp tục?' })
    await nextTick()
    ;(Array.from(document.querySelectorAll('[role="alertdialog"] button')).find((b) => b.textContent!.trim() === 'Hủy') as HTMLButtonElement).click()
    expect(await p2).toBe(false)
    w.unmount()
  })

  it('Escape cancels; destructive dialogs focus the cancel button', async () => {
    const w = mount(ConfirmDialog, { attachTo: document.body })
    const p = confirmDialog({ title: 'Xóa kết nối?', tone: 'danger', confirmText: 'Xóa kết nối' })
    await nextTick()
    await nextTick()
    expect((document.activeElement as HTMLElement)?.textContent?.trim()).toBe('Hủy')
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }))
    expect(await p).toBe(false)
    w.unmount()
  })

  it('renders details and opening a second dialog cancels the first', async () => {
    const w = mount(ConfirmDialog, { attachTo: document.body })
    const first = confirmDialog({ title: 'A' })
    const second = confirmDialog({ title: 'Cloud', details: ['Gemini · RAW', 'Chi phí ~$0.01'], tone: 'warning' })
    expect(await first).toBe(false)
    await nextTick()
    const items = Array.from(document.querySelectorAll('[role="alertdialog"] li')).map((li) => li.textContent)
    expect(items).toEqual(['Gemini · RAW', 'Chi phí ~$0.01'])
    settleConfirm(true)
    expect(await second).toBe(true)
    w.unmount()
  })
})
