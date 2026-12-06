import { createRouter, createWebHistory } from 'vue-router'

import AdminLayout from '@/components/layout/AdminLayout.vue'
import { useSessionStore } from '@/stores/session'
import AuditView from '@/views/AuditView.vue'
import ChangePasswordView from '@/views/ChangePasswordView.vue'
import ClassesView from '@/views/ClassesView.vue'
import DevicesView from '@/views/DevicesView.vue'
import LoginView from '@/views/LoginView.vue'
import NoAccessView from '@/views/NoAccessView.vue'
import NotificationsView from '@/views/NotificationsView.vue'
import OverviewView from '@/views/OverviewView.vue'
import TeachersView from '@/views/TeachersView.vue'

declare module 'vue-router' {
  interface RouteMeta {
    title?: string
    public?: boolean
    requiresAuth?: boolean
    requiresSystemAdmin?: boolean
  }
}

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: LoginView, meta: { public: true } },
    {
      path: '/change-password',
      name: 'change-password',
      component: ChangePasswordView,
      meta: { requiresAuth: true, title: '修改密码' },
    },
    {
      path: '/',
      component: AdminLayout,
      meta: { requiresAuth: true },
      children: [
        {
          path: '',
          name: 'overview',
          component: OverviewView,
          meta: { requiresAuth: true, requiresSystemAdmin: true, title: '总览' },
        },
        {
          path: 'teachers',
          name: 'teachers',
          component: TeachersView,
          meta: { requiresAuth: true, requiresSystemAdmin: true, title: '教师账号' },
        },
        {
          path: 'classes',
          name: 'classes',
          component: ClassesView,
          meta: { requiresAuth: true, requiresSystemAdmin: true, title: '班级' },
        },
        {
          path: 'devices',
          name: 'devices',
          component: DevicesView,
          meta: { requiresAuth: true, requiresSystemAdmin: true, title: '设备' },
        },
        {
          path: 'notifications',
          name: 'notifications',
          component: NotificationsView,
          meta: { requiresAuth: true, requiresSystemAdmin: true, title: '通知' },
        },
        {
          path: 'audit',
          name: 'audit',
          component: AuditView,
          meta: { requiresAuth: true, requiresSystemAdmin: true, title: '审计日志' },
        },
      ],
    },
    {
      path: '/no-access',
      name: 'no-access',
      component: NoAccessView,
      meta: { requiresAuth: true },
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
})

router.beforeEach(async (to) => {
  const session = useSessionStore()
  if (!session.initialized) {
    await session.bootstrap()
  }

  if (to.meta.public) {
    if (session.isAuthenticated) {
      return session.mustChangePassword ? { name: 'change-password' } : { name: 'overview' }
    }
    return true
  }

  if (to.meta.requiresAuth && !session.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }

  if (session.mustChangePassword && to.name !== 'change-password') {
    return { name: 'change-password' }
  }

  if (to.meta.requiresSystemAdmin && !session.isSystemAdmin) {
    return { name: 'no-access' }
  }

  return true
})

window.addEventListener('cn:unauthorized', () => {
  const session = useSessionStore()
  session.handleUnauthorized()
  const current = router.currentRoute.value
  if (current.name !== 'login') {
    router.push({ name: 'login', query: { redirect: current.fullPath } })
  }
})
