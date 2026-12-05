import { defineStore } from 'pinia'

/**
 * Phase 1 deliberately has no fake login state.
 * Real session state is implemented with the Phase 2 authentication API.
 */
export const useSessionStore = defineStore('session', {
  state: () => ({
    authenticated: false as boolean,
    displayName: null as string | null,
  }),
  actions: {
    clear() {
      this.authenticated = false
      this.displayName = null
    },
  },
})
