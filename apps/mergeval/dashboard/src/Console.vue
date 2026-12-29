<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ListFilter, Search, GitPullRequest, GitBranch, ChevronRight, Layers } from '@lucide/vue'
import { type Snapshot, type Entry, active, laneName, label, revision, age, held } from './model'
import Detail from './Detail.vue'
const props = defineProps<{ data: Snapshot; now: number }>()
const route = useRoute()
const filter = ref(''),
  search = ref(''),
  selected = ref<number>()
const exact = route.name === 'Revision' || route.name === 'Unknown'
const history = route.name === 'History'
const signature = [route.params.repo, route.params.pr, route.params.head].join('/')
const all = computed(() =>
  props.data.lanes.flatMap((lane) => lane.jobs.map((job) => ({ lane, job }))),
)
const matches = (e: Entry) =>
  exact
    ? revision(e) === signature
    : (!filter.value || laneName(e.lane) === filter.value) &&
      [e.lane.target.repo, e.lane.target.branch, '#' + e.job.number, e.job.head, label(e.job)].some(
        (v) => v.toLowerCase().includes(search.value.trim().toLowerCase()),
      )
const rows = computed(() =>
  all.value
    .filter(matches)
    .filter((e) => exact || history !== active(e.job))
    .sort((a, b) => (exact || history ? b.job.id - a.job.id : a.job.id - b.job.id)),
)
const idle = computed(() => !exact && !history && !rows.value.length && !search.value)
const recent = computed(() =>
  idle.value
    ? all.value
        .filter(matches)
        .sort((a, b) => b.job.id - a.job.id)
        .slice(0, 5)
    : [],
)
const list = computed(() => (idle.value ? recent.value : rows.value))
const groups = computed(() => {
  if (history || exact || idle.value) return [{ key: '', items: list.value }]
  return props.data.lanes
    .map((l) => ({ key: laneName(l), items: list.value.filter((e) => e.lane === l) }))
    .filter((g) => g.items.length)
})
const current = computed(() => list.value.find((e) => e.job.id === selected.value) ?? list.value[0])
const total = computed(() => all.value.filter((e) => active(e.job)).length)
</script>
<template>
  <section class="toolbar">
    <h1>
      {{ exact ? 'Revision' : history ? 'Job history' : 'Merge queue' }}
      <span v-if="!exact">{{ history || filter || search ? rows.length : total }}</span>
    </h1>
    <template v-if="!exact">
      <label class="control"
        ><ListFilter /><select aria-label="Filter by lane" v-model="filter">
          <option value="">All lanes</option>
          <option v-for="lane in data.lanes" :key="laneName(lane)" :value="laneName(lane)">
            {{ lane.target.repo.split('/')[1] }} / {{ lane.target.branch }}
          </option>
        </select></label
      >
      <label class="control"
        ><Search /><input
          type="search"
          v-model="search"
          aria-label="Search jobs"
          placeholder="Find PR, SHA or state"
      /></label>
    </template>
    <RouterLink v-else class="action" to="/">All lanes</RouterLink>
  </section>
  <div class="workspace" v-if="list.length">
    <label class="picker"
      ><Layers /><select
        aria-label="Select job"
        :value="current?.job.id"
        @change="selected = Number(($event.target as HTMLSelectElement).value)"
      >
        <option v-for="{ job, lane } in list" :key="job.id" :value="job.id">
          {{ idle ? 'Recent · ' : '' }}{{ lane.target.repo.split('/')[1] }} #{{ job.number }} ·
          {{ lane.target.branch }} · Job {{ job.id }} · {{ label(job) }}
        </option>
      </select></label
    >
    <aside aria-label="Jobs">
      <div v-if="idle" class="quiet"><Layers />Queue clear · Recent jobs</div>
      <div v-if="history" class="quiet">Last 50 completed jobs per lane</div>
      <div v-if="exact" class="quiet">Attempts for this revision</div>
      <section v-for="group in groups" :key="group.key" class="group">
        <h2 v-if="group.key">
          <GitBranch />{{ group.key.split('/').slice(1).join('/').replace('@', ' / ')
          }}<small>{{ group.items.length }}</small>
        </h2>
        <button
          class="entry"
          v-for="{ job, lane } in group.items"
          :key="job.id"
          :aria-pressed="current?.job.id === job.id"
          @click="selected = job.id"
        >
          <GitPullRequest /><span class="entry-name"
            ><strong>{{ lane.target.repo.split('/')[1] }} #{{ job.number }}</strong
            ><code
              >{{ job.head.slice(0, 8) }} ·
              {{
                group.key
                  ? job.live
                    ? 'Live'
                    : 'Dry run'
                  : 'Job ' + job.id + ' / ' + lane.target.branch
              }}</code
            ></span
          >
          <span class="entry-meta"
            ><span :class="['status', held(job) ? 'held' : job.state]">{{ label(job) }}</span
            ><small>{{ age(now - job.created) }} ago</small></span
          ><ChevronRight />
        </button>
      </section>
    </aside>
    <Detail :exact="exact" v-if="current" :key="current.job.id" :entry="current" :now="now" />
  </div>
  <section v-else class="center">
    <Layers />
    <h2>{{ exact ? 'Revision unavailable' : idle ? 'Queue clear' : 'No matching jobs' }}</h2>
    <p>
      {{
        exact
          ? 'No attempt for this exact repository, PR and head is in the snapshot.'
          : idle
            ? 'New jobs will appear here automatically.'
            : 'Try another lane, PR number or commit.'
      }}
    </p>
    <RouterLink v-if="exact" class="action" to="/">View queue</RouterLink>
    <button v-else-if="search || filter" class="action" @click="search = filter = ''">
      Clear filters
    </button>
  </section>
</template>
