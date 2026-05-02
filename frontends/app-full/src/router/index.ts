import { createRouter, createWebHistory } from 'vue-router'

import AppLayout from '@/layouts/AppLayout.vue'
import DashboardPage from '@/pages/DashboardPage.vue'
import FinancePage from '@/pages/FinancePage.vue'
import BudgetPage from '@/pages/BudgetPage.vue'
import CategoryBudgetPage from '@/pages/CategoryBudgetPage.vue'
import SettingsPage from '@/pages/SettingsPage.vue'
import WizardPage from '@/pages/WizardPage.vue'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    // First-run wizard — full-screen, outside the main app shell.
    { path: '/wizard', name: 'wizard', component: WizardPage },

    {
      path: '/',
      component: AppLayout,
      children: [
        { path: '',        name: 'dashboard', component: DashboardPage },
        { path: 'finance', name: 'finance',   component: FinancePage },
        { path: 'budget',          name: 'budget',           component: BudgetPage },
        { path: 'category-budget', name: 'category-budget', component: CategoryBudgetPage },
        { path: 'settings',name: 'settings',  component: SettingsPage },
      ],
    },
  ],
})
