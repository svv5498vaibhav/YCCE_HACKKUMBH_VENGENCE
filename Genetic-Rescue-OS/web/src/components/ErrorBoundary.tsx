import { Component, type ReactNode } from 'react'
import { Button } from '@/components/ui/button'

export class ErrorBoundary extends Component<{ children: ReactNode }> {
  state = { failed: false }

  static getDerivedStateFromError() { return { failed: true } }

  render() {
    if (!this.state.failed) return this.props.children
    return <main className="m-12 space-y-4">
      <h1 className="text-2xl font-semibold">The workspace couldn't load</h1>
      <Button onClick={() => window.location.reload()}>Reload workspace</Button>
    </main>
  }
}
