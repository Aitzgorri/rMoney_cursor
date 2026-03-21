import { defineStore } from 'pinia'
import { ref } from 'vue'

const STORAGE_KEY = 'rmoney_backend_url'
const DEFAULT_URL = 'http://127.0.0.1:8000'

export const useSettingsStore = defineStore('settings', () => {
  const backendUrl = ref<string>(
    localStorage.getItem(STORAGE_KEY) ?? DEFAULT_URL,
  )

  function setBackendUrl(url: string) {
    const trimmed = url.trim().replace(/\/$/, '')
    backendUrl.value = trimmed
    localStorage.setItem(STORAGE_KEY, trimmed)
  }

  function resetBackendUrl() {
    setBackendUrl(DEFAULT_URL)
  }

  return { backendUrl, setBackendUrl, resetBackendUrl }
})
