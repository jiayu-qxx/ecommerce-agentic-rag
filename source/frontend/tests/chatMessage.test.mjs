import test from 'node:test'
import assert from 'node:assert/strict'
import { effect, ref, stop } from 'vue'
import { createAssistantMessage, syncCitations } from '../src/composables/chatMessage.js'

test('SSE text updates notify a component before generation finishes', () => {
  const message = createAssistantMessage('test')
  const messages = ref([message])
  let rendered = ''
  const watcher = effect(() => { rendered = messages.value[0].content })
  message.content += '电池容量'
  assert.equal(rendered, '电池容量')
  assert.equal(message.streaming, true)
  message.content += '为 5000mAh'
  assert.equal(rendered, '电池容量为 5000mAh')
  stop(watcher)
})

test('final citation snapshot updates the already open panel', () => {
  const message = createAssistantMessage('test')
  const panelCitations = ref(message.citations)
  message.citations.push({ n: 1, cited: false })
  let rendered = []
  const watcher = effect(() => { rendered = panelCitations.value.map(c => c.cited) })
  syncCitations(message, [{ n: 1, cited: true }])
  assert.equal(panelCitations.value, message.citations)
  assert.deepEqual(rendered, [true])
  stop(watcher)
})

test('an empty final snapshot clears stale candidates', () => {
  const message = createAssistantMessage('test')
  message.citations.push({ n: 1, cited: false })
  syncCitations(message, [])
  assert.deepEqual([...message.citations], [])
})
