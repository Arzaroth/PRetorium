import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import { routes } from './routes'
import '@fontsource-variable/ibm-plex-sans/wght.css'
import './style.css'

createApp(App)
  .use(createRouter({ history: createWebHistory(), routes }))
  .mount('#app')
