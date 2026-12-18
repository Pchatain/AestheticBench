import type { LabelResponse, LabelSave } from './types'

// Served by src/aestheticbench/annotate/api.py (make backend); Vite proxies /api to it.
const API_BASE = '/api'

export async function fetchModels(): Promise<{ models: string[]; labeller: string }> {
  const res = await fetch(`${API_BASE}/labels/models`)
  return res.json()
}

export async function fetchResponses(model: string): Promise<{ responses: LabelResponse[] }> {
  const res = await fetch(`${API_BASE}/labels/responses?${new URLSearchParams({ model })}`)
  return res.json()
}

export async function saveLabels(data: LabelSave): Promise<void> {
  const res = await fetch(`${API_BASE}/labels`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  })
  if (!res.ok) {
    const error = await res.json()
    throw new Error(error.detail || 'Failed to save labels')
  }
}
