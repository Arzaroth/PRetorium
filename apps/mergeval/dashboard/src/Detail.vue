<script setup lang="ts">
import { computed } from 'vue'
import {
  ArrowUpRight,
  TriangleAlert,
  GitMerge,
  GitCommitHorizontal,
  ExternalLink,
  ArrowRight,
  ShieldCheck,
} from '@lucide/vue'
import { type Entry, active, held, label, review, revision, age } from './model'
import Junction from './Junction.vue'
const { entry, now } = defineProps<{ entry: Entry; now: number; exact: boolean }>()
const job = computed(() => entry.job)
const github = computed(() => 'https://github.com/' + entry.lane.target.repo)
const ocr = computed(() => review(entry, import.meta.env.VITE_SOCRATES_ORIGIN))
const message = computed(
  () =>
    job.value.reason ||
    {
      queued: 'Waiting for the lane and an integration slot.',
      dispatching: 'Requesting a run for this candidate.',
      testing: 'Checking the combined tree in GitHub Actions.',
      merging: 'Waiting for GitHub to confirm the merge.',
      verified: 'Dry run passed. No merge was requested.',
      merged: 'Merge confirmed. The parents and tree match.',
      failed: 'Integration stopped. Inspect the job before resubmitting.',
      cancelled: 'Consent withdrawn before the merge reservation.',
    }[job.value.state],
)
</script>
<template>
  <article>
    <div class="title">
      <div>
        <h2>
          <a :href="github + '/pull/' + job.number"
            >{{ entry.lane.target.repo }} <span>#{{ job.number }}</span
            ><ArrowUpRight
          /></a>
        </h2>
        <p>
          Job {{ job.id }} · {{ job.live ? 'Live merge' : 'Dry run' }} · Enqueued
          {{ age(now - job.created) }} ago
        </p>
      </div>
      <span :class="['status', held(job) ? 'held' : job.state]">{{ label(job) }}</span>
    </div>
    <Junction :job="job" :target="entry.lane.target.branch" :github="github" />
    <div class="message" :class="{ warning: held(job) || job.state === 'failed' }">
      <TriangleAlert v-if="held(job) || job.state === 'failed'" /><ShieldCheck
        v-else-if="job.state === 'verified' || job.state === 'merged'"
      /><ArrowRight v-else />{{ message }}
    </div>
    <dl>
      <div>
        <dt>Candidate CI</dt>
        <dd>
          <a v-if="job.run" :href="github + '/actions/runs/' + job.run"
            >Run #{{ job.run }}<ExternalLink /></a
          ><template v-else>No run recorded</template>
        </dd>
      </div>
      <div v-if="job.preview">
        <dt>Preview only</dt>
        <dd>
          <a v-if="job.previewRun" :href="github + '/actions/runs/' + job.previewRun"
            >{{ job.preview }} · #{{ job.previewRun }}<ExternalLink /></a
          ><template v-else>{{ job.preview }}</template>
        </dd>
      </div>
      <div v-if="job.tree">
        <dt>Candidate tree</dt>
        <dd>
          <code :title="job.tree">{{ job.tree.slice(0, 12) }}</code>
        </dd>
      </div>
      <div v-if="job.result">
        <dt>{{ job.state === 'merged' ? 'Merge commit' : 'Reported commit' }}</dt>
        <dd>
          <a :href="github + '/commit/' + job.result"
            ><GitMerge /><code>{{ job.result.slice(0, 12) }}</code></a
          >
        </dd>
      </div>
      <div>
        <dt>Submitted</dt>
        <dd>{{ new Date(job.created * 1000).toISOString().slice(0, 19).replace('T', ' ') }} UTC</dd>
      </div>
    </dl>
    <div class="links">
      <RouterLink v-if="!exact" :to="'/merges/' + revision(entry)" class="action"
        ><GitCommitHorizontal />Revision history</RouterLink
      >
      <a v-if="ocr" class="action primary" :href="ocr">Review in sOCRates<ArrowUpRight /></a>
    </div>
  </article>
</template>
