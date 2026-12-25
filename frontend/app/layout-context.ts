'use client'

import { createContext, useContext } from 'react'

type LayoutContextType = {
  agentId: string // the agent of the open chat, or the one chosen for a new chat
}

export const LayoutContext = createContext<LayoutContextType | null>(null)

export function useLayoutContext() {
  const context = useContext(LayoutContext)
  if (!context) {
    throw new Error('useLayoutContext must be used within a LayoutProvider')
  }
  return context
}
