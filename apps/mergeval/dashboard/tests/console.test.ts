// @vitest-environment happy-dom
import { describe, it, expect, vi, afterEach } from 'vitest'
import { mount, flushPromises, enableAutoUnmount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '../src/App.vue'
import { routes } from '../src/routes'
import { clock, review, stale, snapshot } from '../src/model'

const head = 'b'.repeat(40)
const job = {
  id: 4,
  number: 8,
  head,
  state: 'testing',
  live: 1,
  reason: '',
  created: clock(),
  started: clock(),
  base: 'a'.repeat(40),
  tree: 'c'.repeat(40),
  candidate: 'd'.repeat(40),
  result: '',
  run: 42,
  preview: '',
  previewRun: 0,
}
const lane = {
  target: { repo: 'Arzaroth/Mergeval', branch: 'master', repository_id: 7, live: true },
  updated: clock(),
  blocked: 0,
  jobs: [
    job,
    { ...job, id: 3, state: 'verified', live: 0 },
    { ...job, id: 1, state: 'failed', head: 'f'.repeat(40) },
  ],
}
const data = { generated: clock(), busy: 1, slots: 2, lanes: [lane] }
const load = async (path = '/', payload: unknown = data) => {
  const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => payload })
  vi.stubGlobal('fetch', fetcher)
  const router = createRouter({ history: createMemoryHistory(), routes })
  await router.push(path)
  const wrapper = mount(App, { global: { plugins: [router] } })
  await flushPromises()
  return { router, wrapper, fetcher }
}
enableAutoUnmount(afterEach)
afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})
describe('Revision identity', () => {
  it('only links the exact head to a configured origin', () => {
    const parsed = snapshot.parse(data).lanes[0]
    const entry = { lane: parsed, job: parsed.jobs[0] }
    expect(review(entry, 'https://review.test/')).toBe('https://review.test/reviews/7/8/' + head)
    for (const origin of [
      undefined,
      'broken',
      'javascript:alert(1)',
      'https://bad.test/path',
      'http://bad.test',
    ])
      expect(review(entry, origin)).toBeUndefined()
  })
  it('keeps all attempts and separates dry verification', async () => {
    const { wrapper } = await load('/merges/7/8/' + head)
    const rows = wrapper.findAll('.entry')
    expect(rows).toHaveLength(2)
    await rows[1].trigger('click')
    expect(wrapper.get('article').text()).toContain('No merge was requested')
  })
  it.each(['7/8/' + head.slice(0, 8), '8/8/' + head, '7/9/' + head, '7/8/' + 'c'.repeat(40)])(
    'never substitutes the latest job for %s',
    async (part) => {
      const { wrapper } = await load('/merges/' + part)
      expect(wrapper.text()).toContain('Revision unavailable')
      expect(wrapper.find('article').exists()).toBe(false)
    },
  )
})
describe('Queue feed', () => {
  it('switches from queue to history and health', async () => {
    const { wrapper, router } = await load()
    expect(wrapper.findAll('.entry')).toHaveLength(1)
    await router.push('/history')
    expect(wrapper.findAll('.entry')).toHaveLength(2)
    await wrapper.get('input').setValue('failed')
    expect(wrapper.findAll('.entry')).toHaveLength(1)
    await router.push('/health')
    expect(wrapper.text()).not.toContain('Last integration failed')
  })
  it('distinguishes empty, missing and stale snapshots', async () => {
    expect(stale(200, 81)).toBe(false)
    expect(stale(200, 80)).toBe(true)
    expect((await load('/', {})).wrapper.text()).toContain('Snapshot unavailable')
    const { wrapper } = await load('/', {
      ...data,
      generated: clock() - 200,
      lanes: [{ ...lane, jobs: [] }],
    })
    expect(wrapper.text()).toContain('Snapshot stale')
    expect(wrapper.text()).toContain('Queue clear')
  })
  it('keeps the previous snapshot on refresh failure', async () => {
    const { wrapper, fetcher } = await load()
    fetcher.mockResolvedValueOnce({ ok: false })
    await wrapper.get('[aria-label="Refresh snapshot"]').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Refresh failed')
    expect(wrapper.get('article').text()).toContain('Testing')
  })
})

describe('Operator edge cases', () => {
  it('shows a stopped pre-dispatch job without pending revisions', async () => {
    const cancelled = { ...job, state: 'cancelled', base: '', candidate: '', tree: '', run: 0 }
    const { wrapper } = await load('/history', { ...data, lanes: [{ ...lane, jobs: [cancelled] }] })
    expect(wrapper.get('figure').text()).toContain('Stopped')
    expect(wrapper.get('figure').text()).not.toContain('Pending')
  })
  it('keeps the previous data for invalid dates', async () => {
    const { wrapper, fetcher } = await load()
    fetcher.mockResolvedValueOnce({
      ok: true,
      json: async () => ({
        ...data,
        lanes: [{ ...lane, jobs: [{ ...job, created: 8_640_000_000_001 }] }],
      }),
    })
    await wrapper.get('[aria-label="Refresh snapshot"]').trigger('click')
    await flushPromises()
    expect(wrapper.text()).toContain('Refresh failed')
    expect(wrapper.get('article').text()).toContain('Testing')
  })
  it('can mount and change theme without storage access', async () => {
    vi.stubGlobal(
      'localStorage',
      new Proxy(
        {},
        {
          get() {
            throw new DOMException('Denied', 'SecurityError')
          },
        },
      ),
    )
    const { wrapper } = await load()
    const before = wrapper.classes('dark')
    await wrapper.get('[aria-label$="theme"]').trigger('click')
    expect(wrapper.classes('dark')).toBe(!before)
  })
  it('flags the last failed job even if queued long before failure', async () => {
    const failed = { ...job, state: 'failed', created: clock() - 7200 }
    const { wrapper } = await load('/health', { ...data, lanes: [{ ...lane, jobs: [failed] }] })
    expect(wrapper.text()).toContain('Last integration failed')
  })
})

it('does not mask a failed integration with a newer cancellation', async () => {
  const jobs = [
    { ...job, id: 6, state: 'cancelled' },
    { ...job, id: 5, state: 'failed' },
  ]
  const { wrapper } = await load('/health', { ...data, lanes: [{ ...lane, jobs }] })
  expect(wrapper.get('.beat').text()).toContain('Last integration failed')
})

it('shows a merge that GitHub has not confirmed', async () => {
  const at = async (reason: string) => {
    const merging = { ...job, state: 'merging', reason }
    const { wrapper } = await load('/health', {
      ...data,
      lanes: [{ ...lane, jobs: [merging] }],
    })
    return wrapper.get('.beat').text()
  }
  expect(await at('')).toContain('Merge not confirmed yet')
  const held = await at('Outcome uncertain')
  expect(held).toContain('Reconciliation required')
  expect(held).not.toContain('Merge not confirmed yet')
})
