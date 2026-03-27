<script setup lang="ts">
import { computed, onMounted, watch } from 'vue'
import { storeToRefs } from 'pinia'
import { RouterView, useRouter, useRoute } from 'vue-router'
import { useQuery } from '@tanstack/vue-query'
import { useSettingsStore } from '@/stores/settings'
import { useAppStore } from '@/stores/app'
import { apiGet, type AppSettingOut } from '@/api/client'
import { useThemeClass } from '@/composables/useThemeClass'

const router       = useRouter()
const route        = useRoute()
const settingsStore = useSettingsStore()
const { backendUrl } = storeToRefs(settingsStore)
const appStore     = useAppStore()

const { data: appSetting } = useQuery({
  queryKey: computed(() => ['app-setting', backendUrl.value]),
  queryFn: () => apiGet<AppSettingOut>('/settings/'),
  retry: 1,
})

const themePreference = computed(() => appSetting.value?.theme)
useThemeClass(themePreference)

onMounted(async () => {
  await appStore.fetchWizardStatus(settingsStore.backendUrl)
})

// Redirect to wizard when status is known and wizard is not yet completed,
// unless the user is already on the wizard page.
watch(
  () => appStore.wizardCompleted,
  (completed) => {
    if (completed === false && route.name !== 'wizard') {
      router.replace('/wizard')
    }
  },
)
</script>

<template>
  <div class="h-full min-h-0">
    <RouterView />
  </div>
</template>
