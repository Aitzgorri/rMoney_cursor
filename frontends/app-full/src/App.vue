<script setup lang="ts">
import { onMounted, watch } from 'vue'
import { RouterView, useRouter, useRoute } from 'vue-router'
import { useSettingsStore } from '@/stores/settings'
import { useAppStore } from '@/stores/app'

const router       = useRouter()
const route        = useRoute()
const settingsStore = useSettingsStore()
const appStore     = useAppStore()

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
  <RouterView />
</template>
