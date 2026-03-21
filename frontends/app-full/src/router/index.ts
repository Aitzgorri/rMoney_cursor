import { createRouter, createWebHistory } from 'vue-router'

import AppLayout from '@/layouts/AppLayout.vue'
import DashboardPage from '@/pages/DashboardPage.vue'
import FinancePage from '@/pages/FinancePage.vue'
import BudgetPage from '@/pages/BudgetPage.vue'
import SettingsPage from '@/pages/SettingsPage.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/',
      component: AppLayout,
      children: [
        { path: '',        name: 'dashboard', component: DashboardPage },
        { path: 'finance', name: 'finance',   component: FinancePage },
        { path: 'budget',  name: 'budget',    component: BudgetPage },
        { path: 'settings',name: 'settings',  component: SettingsPage },
      ],
    },
  ],
})
