export interface Health {
  status: 'ok' | 'degraded'
  mongodb: 'connected' | 'disconnected' | 'setup_failed'
}

export interface Version {
  name: string
  version: string
  schemaVersion: 1
}
