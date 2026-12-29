import { z } from 'zod'
import { ref, shallowRef, onMounted, onUnmounted } from 'vue'
z.config({ jitless: true })
const sha = z.string().regex(/^[0-9a-f]{40}$/)
const maybeSha = sha.or(z.literal(''))
const id = z.int().positive(),
  count = z.int().nonnegative()
const timestamp = id.max(8_640_000_000_000)
const job = z.object({
  id,
  number: id,
  head: sha,
  created: timestamp,
  started: count,
  live: z.union([z.literal(1), z.literal(0)]),
  state: z.enum([
    'queued',
    'dispatching',
    'testing',
    'merging',
    'verified',
    'merged',
    'failed',
    'cancelled',
  ]),
  reason: z.string(),
  base: maybeSha,
  candidate: maybeSha,
  tree: maybeSha,
  result: maybeSha,
  run: count,
  preview: z.enum(['', 'dispatching', 'testing', 'passed', 'failed', 'invalidated', 'unavailable']),
  previewRun: count,
})
const lane = z.object({
  target: z.object({
    repo: z.string().regex(/^[\w.-]+\/[\w.-]+$/),
    branch: z.string().min(1),
    repository_id: id,
    live: z.boolean(),
  }),
  updated: count,
  blocked: count,
  jobs: z.array(job),
})
export const snapshot = z.object({
  generated: timestamp,
  slots: id.max(64),
  busy: count,
  lanes: z.array(lane).min(1),
})
export type Snapshot = z.infer<typeof snapshot>
export type Lane = z.infer<typeof lane>
export type Job = z.infer<typeof job>
export type Entry = { lane: Lane; job: Job }
export const active = (job: Job) =>
  ['queued', 'dispatching', 'testing', 'merging'].includes(job.state)
export const held = (job: Job) => job.state === 'merging' && !!job.reason
export const label = (job: Job) =>
  held(job) ? 'Lane held' : job.state[0].toUpperCase() + job.state.slice(1)
export const laneName = (l: Lane) => l.target.repo + '@' + l.target.branch
export const age = (seconds: number) => {
  const n = Math.max(0, Math.floor(seconds))
  return n < 60
    ? n + 's'
    : n < 3600
      ? Math.floor(n / 60) + 'm ' + (n % 60) + 's'
      : n < 86400
        ? Math.floor(n / 3600) + 'h ' + Math.floor((n % 3600) / 60) + 'm'
        : Math.floor(n / 86400) + 'd'
}
export function revision(e: Entry) {
  return [e.lane.target.repository_id, e.job.number, e.job.head].join('/')
}
export function review(e: Entry, origin: string | undefined) {
  if (!origin) return
  if (!URL.canParse(origin)) return
  const url = new URL(origin)
  if (url.protocol !== 'https:' || url.origin !== origin.replace(/\/$/, '')) return
  return url.origin + '/reviews/' + revision(e)
}
export const stale = (now: number, generated: number) =>
  now - generated >= 120 || generated - now > 30
export const clock = () => Math.floor(Date.now() / 1000)
export function useSnapshot() {
  const data = shallowRef<Snapshot>()
  const error = ref(false),
    loading = ref(false),
    now = ref(clock())
  let timer: number,
    ticker: number,
    stopped = false,
    request: AbortController | undefined
  async function refresh() {
    if (stopped || loading.value) return
    clearTimeout(timer)
    loading.value = true
    request = new AbortController()
    const timeout = window.setTimeout(() => request?.abort(), 10000)
    try {
      const response = await fetch('/data/status.json', {
        cache: 'no-store',
        signal: request.signal,
      })
      if (!response.ok) throw Error()
      data.value = snapshot.parse(await response.json())
      error.value = false
    } catch {
      error.value = true
    } finally {
      clearTimeout(timeout)
      loading.value = false
      now.value = clock()
      if (!stopped)
        timer = window.setTimeout(
          refresh,
          !document.hidden && data.value?.lanes.some((l) => l.jobs.some(active)) ? 5000 : 30000,
        )
    }
  }
  function resume() {
    if (!document.hidden) refresh()
  }
  onMounted(() => {
    refresh()
    ticker = window.setInterval(() => (now.value = clock()), 1000)
    document.addEventListener('visibilitychange', resume)
  })
  onUnmounted(() => {
    stopped = true
    clearTimeout(timer)
    clearInterval(ticker)
    request?.abort()
    document.removeEventListener('visibilitychange', resume)
  })
  return { data, error, loading, now, refresh }
}
