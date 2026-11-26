import { reactive } from 'vue'

/** SSE 回调必须修改响应式对象，页面才能逐段显示内容。 */
export function createAssistantMessage(id) {
  return reactive({
    id, role: 'assistant', content: '', citations: [], trace: [],
    agentMeta: null, streaming: true
  })
}

/** 保留引用数组身份，让当前打开的面板同步最终引用状态。 */
export function syncCitations(message, citations) {
  if (Array.isArray(citations)) {
    message.citations.splice(0, message.citations.length, ...citations)
  }
}
