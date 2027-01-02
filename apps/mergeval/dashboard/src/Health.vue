<script setup lang="ts">
import { Activity, TriangleAlert } from '@lucide/vue'
import { type Snapshot, type Lane, age, active, held, laneName } from './model'
const { data, now } = defineProps<{ data: Snapshot; now: number }>()
function issues(l: Lane) {
  return [
    (!l.updated || now - l.updated >= 600 || l.updated > now) && 'Heartbeat missing',
    l.blocked > now && 'Rate limited for ' + age(l.blocked - now),
    l.jobs.some(held)
      ? 'Reconciliation required'
      : l.jobs.some((j) => j.state === 'merging') && 'Merge not confirmed yet',
    l.jobs.some((j) => active(j) && now - j.created >= 3600) && 'Waiting over an hour',
    l.jobs.find((j) => !active(j) && j.state !== 'cancelled')?.state === 'failed' &&
      'Last integration failed',
  ]
    .filter(Boolean)
    .join(' · ')
}
</script>
<template>
  <section class="toolbar"><h1>Lane health</h1></section>
  <section class="health">
    <div v-for="lane in data.lanes" :key="laneName(lane)" class="beat">
      <TriangleAlert class="warning" v-if="issues(lane)" /><Activity v-else />
      <div>
        <h2>{{ lane.target.repo }} / {{ lane.target.branch }}</h2>
        <p>
          {{ lane.target.live ? 'Live' : 'Dry run' }} ·
          {{ lane.jobs.filter(active).length }} pending
        </p>
      </div>
      <div>
        <strong :class="{ warning: issues(lane) }">{{ issues(lane) || 'No lane alerts' }}</strong>
        <p>
          {{
            lane.updated
              ? 'Last heartbeat ' + age(now - lane.updated) + ' ago'
              : 'No heartbeat recorded'
          }}
        </p>
      </div>
    </div>
  </section>
</template>
