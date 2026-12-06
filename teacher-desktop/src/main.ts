import { createApp } from 'vue'

import App from './App.vue'
import { api } from './lib/api'
import { loadServerUrl } from './lib/server-config'
import './styles.css'

api.setBaseUrl(loadServerUrl())
createApp(App).mount('#app')
