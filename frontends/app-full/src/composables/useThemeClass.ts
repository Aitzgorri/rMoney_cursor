import { watch, onUnmounted, type Ref } from 'vue'

export type ThemePreference = 'light' | 'dark' | 'system' | string | undefined

let activeMq: MediaQueryList | null = null
let mqListener: (() => void) | null = null

function detachSystemListener(): void {
  if (activeMq && mqListener) {
    activeMq.removeEventListener('change', mqListener)
  }
  activeMq = null
  mqListener = null
}

/**
 * Apply theme to `<html>`: `light` / `dark` / `system` (OS) / anything else → system.
 */
export function applyThemeClass(theme: ThemePreference): void {
  const root = document.documentElement
  detachSystemListener()

  if (theme === 'dark') {
    root.classList.add('dark')
    return
  }
  if (theme === 'light') {
    root.classList.remove('dark')
    return
  }

  const mq = window.matchMedia('(prefers-color-scheme: dark)')
  const sync = (): void => {
    root.classList.toggle('dark', mq.matches)
  }
  sync()
  mqListener = () => sync()
  mq.addEventListener('change', mqListener)
  activeMq = mq
}

/** Keep `<html class="dark">` in sync with a reactive theme from settings. */
export function useThemeClass(themeRef: Ref<ThemePreference>): void {
  watch(themeRef, (t) => applyThemeClass(t), { immediate: true })
  onUnmounted(() => detachSystemListener())
}
