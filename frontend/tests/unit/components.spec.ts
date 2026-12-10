import { describe, it, expect, beforeEach } from 'vitest'
import { mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import ElementPlus from 'element-plus'
import { createRouter, createMemoryHistory } from 'vue-router'
import TranscriptView from '@/components/TranscriptView.vue'
import TranscriptCompare from '@/components/TranscriptCompare.vue'
import ProviderSelect from '@/components/ProviderSelect.vue'
import ErrorNotice from '@/components/common/ErrorNotice.vue'
import { useAppStore } from '@/stores/app'
import { i18n, setLocale } from '@/i18n'

const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<div />' } }] })
const plugins = [ElementPlus, i18n, router]

describe('TranscriptView', () => {
  beforeEach(() => setLocale('en'))
  it('shows empty state, final segments with timestamps and partial text', async () => {
    const w = mount(TranscriptView, { props: { segments: [] }, global: { plugins } })
    expect(w.text()).toContain('No transcript yet')
    await w.setProps({ segments: [{ start: 0, end: 10, text: 'xin chào' }, { start: 10, end: 12, text: '', silence: true }], partial: { start: 12, end: 14, text: 'các bạn' } })
    expect(w.text()).toContain('00:00–00:10')
    expect(w.text()).toContain('xin chào')
    expect(w.find('[data-testid="partial"]').text()).toContain('các bạn')
    await w.find('.ts').trigger('click')
    expect(w.emitted('seek')![0]).toEqual([0])
  })
  it('switches language without losing its content', async () => {
    const w = mount(TranscriptView, { props: { segments: [] }, global: { plugins } })
    setLocale('vi')
    await w.vm.$nextTick()
    expect(w.text()).toContain('Chưa có văn bản')
    setLocale('en')
  })
})

describe('TranscriptCompare', () => {
  beforeEach(() => setLocale('en'))
  it('renders reference and per-target diffs with human labels', () => {
    const w = mount(TranscriptCompare, { props: { itemId: 'a', reference: 'một hai ba', targets: { cpu: [{ item: 'a', text: 'một hay ba' }], gpu: [] }, labels: { cpu: 'Parakeet · CPU' } }, global: { plugins } })
    expect(w.text()).toContain('một hai ba')
    expect(w.find('.transcript .diff-sub').text()).toBe('hay')
    expect(w.text()).toContain('Parakeet · CPU')
    expect(w.text()).toContain('1 wrong · 0 missing · 0 added')
    expect(w.text()).toContain('No successful run.')
  })
})

describe('ProviderSelect', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    setLocale('vi')
  })
  it('explains local vs cloud and links unconfigured providers to the setup guide', async () => {
    const store = useAppStore()
    store.models = [
      { id: 'parakeet-ctc-0.6b-vi', name: 'Parakeet', type: 'local', configured: true, status: {}, capabilities: { gpu: true, precisions: ['fp32', 'fp16'], buffered_streaming: true } },
      { id: 'gemini', name: 'Gemini', type: 'cloud', configured: false, configured_reason: 'GEMINI_API_KEY not set', status: {}, capabilities: { buffered_streaming: true } },
    ] as any
    const w = mount(ProviderSelect, { props: { modelValue: 'parakeet-ctc-0.6b-vi' }, global: { plugins } })
    expect(w.text()).toContain('Xử lý trực tiếp trên máy')
    await w.setProps({ modelValue: 'gemini' })
    expect(w.text()).toContain('Chưa cấu hình kết nối')
    expect(w.find('a[href="/guide/setup-gemini"]').exists()).toBe(true)
    expect(w.text()).toContain('GEMINI_API_KEY not set')
  })
})

describe('ErrorNotice', () => {
  it('shows what happened and what to do, technical details on demand', async () => {
    setLocale('vi')
    const w = mount(ErrorNotice, { props: { error: { code: 'gpu_out_of_memory', message: 'CUDA out of memory' } }, global: { plugins } })
    expect(w.text()).toContain('Bộ nhớ card đồ họa (VRAM) không đủ')
    expect(w.text()).not.toContain('CUDA out of memory')
    await w.find('button.link-btn').trigger('click')
    expect(w.text()).toContain('CUDA out of memory')
    setLocale('en')
    await w.vm.$nextTick()
    expect(w.text()).toContain('Not enough graphics card memory')
    expect(i18n.global.locale.value).toBe('en')
  })
})
