import type { RouteRecordRaw } from 'vue-router'
import Console from './Console.vue'
import Health from './Health.vue'
export const routes: RouteRecordRaw[] = [
  { name: 'Queue', path: '/', component: Console },
  { name: 'History', path: '/history', component: Console },
  { name: 'Revision', path: '/merges/:repo/:pr/:head', component: Console },
  { name: 'Health', path: '/health', component: Health },
  { name: 'Unknown', path: '/:pathMatch(.*)*', component: Console },
]
