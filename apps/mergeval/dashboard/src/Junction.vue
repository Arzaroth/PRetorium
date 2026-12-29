<script setup lang="ts">
import { computed } from 'vue'
import { GitMerge, GitCommitHorizontal, FlaskConical, Check, X, Clock3 } from '@lucide/vue'
import { type Job, held } from './model'
const { job, target, github } = defineProps<{ job: Job; target: string; github: string }>()
const done = computed(() => ['merged', 'verified'].includes(job.state))
const stop = computed(() => ['failed', 'cancelled'].includes(job.state))
</script>
<template>
  <figure aria-label="Integration path" :class="{ done, stop, running: job.state === 'testing' }">
    <svg class="rails" viewBox="0 0 1000 200" preserveAspectRatio="none" aria-hidden="true">
      <path class="base" d="M142 49 H249 C351 49 319 100 429 100 H558" />
      <path class="topic" d="M142 151 H249 C351 151 319 100 429 100 H558" />
      <path class="trunk" d="M423 100 H557" />
      <path class="future" d="M558 100 H864" />
    </svg>
    <div
      v-for="(node, i) in [
        { name: target, sha: job.base },
        { name: 'PR #' + job.number, sha: job.head },
      ]"
      :key="i"
      :class="['station', i ? 'topic' : 'base']"
    >
      <b :title="node.name">{{ node.name }}</b><GitCommitHorizontal />
      <a v-if="node.sha" :title="node.sha" :href="github + '/commit/' + node.sha"
        ><code>{{ node.sha.slice(0, 8) }}</code></a
      ><small v-else>{{ stop ? 'Unavailable' : 'Pending' }}</small>
    </div>
    <div class="station junction">
      <b>Candidate</b><span><FlaskConical /></span>
      <a v-if="job.candidate" :title="job.candidate" :href="github + '/commit/' + job.candidate"
        ><code>{{ job.candidate.slice(0, 8) }}</code></a
      ><small v-else>{{ stop ? 'Unavailable' : 'Pending' }}</small>
    </div>
    <div class="station exit">
      <b>{{ job.live ? 'Merge' : 'Verify' }}</b>
      <span
        ><Check v-if="done" /><X v-else-if="stop" /><Clock3
          v-else-if="job.state === 'merging'" /><GitMerge v-else
      /></span>
      <small>{{ done ? 'Confirmed' : stop ? 'Stopped' : held(job) ? 'Held' : 'Pending' }}</small>
    </div>
  </figure>
</template>
