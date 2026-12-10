// UI internationalization. UI language is independent from transcription / summary / TTS language:
// switching it never changes provider options, never reloads the page and never touches running sessions.
import { createI18n } from 'vue-i18n'
import vi from './locales/vi'
import en from './locales/en'

export type UiLocale = 'vi' | 'en'
export const SUPPORTED_LOCALES: UiLocale[] = ['vi', 'en']
export const LOCALE_STORAGE_KEY = 'uiLocale'
export const DEFAULT_LOCALE: UiLocale = 'vi'

function initialLocale(): UiLocale {
  try {
    const saved = localStorage.getItem(LOCALE_STORAGE_KEY)
    if (saved && (SUPPORTED_LOCALES as string[]).includes(saved)) return saved as UiLocale
  } catch {
    /* storage unavailable */
  }
  return DEFAULT_LOCALE
}

export const i18n = createI18n({
  legacy: false,
  locale: initialLocale(),
  fallbackLocale: 'en',
  messages: { vi, en },
  missingWarn: false,
  fallbackWarn: false,
})

export function currentLocale(): UiLocale {
  return i18n.global.locale.value as UiLocale
}

/** BCP 47 tag used for Intl formatting. */
export function intlTag(l: UiLocale = currentLocale()): string {
  return l === 'vi' ? 'vi-VN' : 'en-US'
}

export function setLocale(l: UiLocale) {
  i18n.global.locale.value = l
  try {
    localStorage.setItem(LOCALE_STORAGE_KEY, l)
  } catch {
    /* ignore */
  }
  if (typeof document !== 'undefined') document.documentElement.lang = l
}

if (typeof document !== 'undefined') document.documentElement.lang = currentLocale()

export const t = (key: string, params?: Record<string, unknown>) => i18n.global.t(key, params ?? {})
export const te = (key: string) => i18n.global.te(key)
