<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  Activity,
  History,
  Layers,
  Sun,
  Moon,
  RefreshCw,
  LockKeyhole,
  TriangleAlert,
} from '@lucide/vue'
import { useSnapshot, stale, age } from './model'
import logo from '../../icon.png'
const { data, error, loading, now, refresh } = useSnapshot()
const route = useRoute()
const tabs = { Queue: Layers, History, Health: Activity }
function initialTheme() {
  const preferred = matchMedia('(prefers-color-scheme: dark)').matches
  try {
    const saved = localStorage.getItem('theme')
    return saved ? saved === 'dark' : preferred
  } catch {
    return preferred
  }
}
const dark = ref(initialTheme())
function toggle() {
  dark.value = !dark.value
  try {
    localStorage.setItem('theme', dark.value ? 'dark' : 'light')
  } catch {
    return
  }
}
const warn = computed(() =>
  error.value
    ? 'Refresh failed'
    : data.value && stale(now.value, data.value.generated)
      ? 'Snapshot stale'
      : '',
)
</script>
<template>
  <div class="shell" :class="{ dark }">
    <header>
      <RouterLink class="brand" to="/"><img :src="logo" alt="" />Mergeval</RouterLink>
      <nav>
        <RouterLink
          v-for="(icon, name) in tabs"
          :key="name"
          :to="{ name }"
          :class="{ current: route.name === name }"
          ><component :is="icon" />{{ name }}</RouterLink
        >
      </nav>
      <div class="tools">
        <span v-if="data" :class="['sync', { warning: warn }]"
          ><TriangleAlert v-if="warn" /><i v-else /><span role="status">{{
            warn || 'Updated'
          }}</span>
          {{ age(now - data.generated) }} ago</span
        >
        <button aria-label="Refresh snapshot" :disabled="loading" @click="refresh">
          <RefreshCw />
        </button>
        <button :aria-label="dark ? 'Use light theme' : 'Use dark theme'" @click="toggle">
          <Sun v-if="dark" /><Moon v-else />
        </button>
      </div>
    </header>
    <main v-if="data">
      <RouterView v-slot="{ Component }"
        ><component :is="Component" :key="route.path" :data="data" :now="now"
      /></RouterView>
    </main>
    <main v-else class="center">
      <template v-if="error"
        ><TriangleAlert />
        <h1>Snapshot unavailable</h1>
        <p>Check the publisher and access to the snapshot. Retrying automatically.</p>
        <button class="action" @click="refresh" :disabled="loading">Try again</button></template
      ><template v-else>Loading queue…</template>
    </main>
    <footer>
      <span><LockKeyhole /> Read only</span
      ><template v-if="data"
        ><span class="capacity"
          ><i
            v-for="n in Math.min(64, data.slots)"
            :key="n"
            :class="{ occupied: n <= data.busy }"
          />{{ data.busy }} of {{ data.slots }} slots in use</span
        ><time :title="new Date(data.generated * 1000).toUTCString()"
          >Snapshot {{ new Date(data.generated * 1000).toISOString().slice(11, 19) }} UTC</time
        ></template
      >
    </footer>
  </div>
</template>
