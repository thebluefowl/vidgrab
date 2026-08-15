import { ref } from 'vue'

// One error bar for the whole app. Anything that fails says so here and stays
// until dismissed, instead of being overwritten by the next link check.
const message = ref('')

export function useAlert() {
  return {
    message,
    fail: (msg: string) => {
      message.value = msg
    },
    clear: () => {
      message.value = ''
    },
  }
}

// Nothing should fail silently. A rejected promise nobody awaited would
// otherwise only exist in a console nobody opens in a desktop window.
export function installGlobalErrorHandlers() {
  addEventListener('unhandledrejection', (e) => {
    message.value = (e.reason as Error)?.message || String(e.reason || 'Something went wrong.')
  })
  addEventListener('error', (e) => {
    if (e.message) message.value = e.message
  })
}
