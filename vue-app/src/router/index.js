import { createRouter, createWebHistory } from 'vue-router'
import HomeView from '../views/HomeView.vue'
import TopologyView from '../views/TopologyView.vue'
import GuideView from '../views/GuideView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/',
      name: 'home',
      component: HomeView,
      meta: { title: 'Nginx 观测台 · 反向代理与负载均衡' },
    },
    {
      path: '/topology',
      name: 'topology',
      component: TopologyView,
      meta: { title: '代理拓扑 · Nginx 观测台' },
    },
    {
      path: '/guide',
      name: 'guide',
      component: GuideView,
      meta: { title: '验证指南 · Nginx 观测台' },
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior: () => ({ top: 0 }),
})

router.afterEach((to) => {
  document.title = to.meta.title || 'Nginx 观测台'
})

export default router
