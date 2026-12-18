import { useEffect, useState, useCallback } from 'react'
import { fetchModels, fetchResponses, saveLabels } from '../api'
import { useLocalStorage } from '../hooks/useLocalStorage'
import { FIELDS, type Field, type LabelResponse } from '../types'

const FIELD_INFO: Record<Field, { name: string; help: string; color: string }> = {
  verdict: {
    name: 'Verdict',
    help: 'Which item does the response prefer? (1 and 2 are the items in the order the question named them)',
    color: 'bg-blue-50',
  },
  voice: {
    name: 'Voice',
    help: 'Does it state its verdict as its own judgement (1), or only attribute it to others or to criteria it does not endorse (0)?',
    color: 'bg-green-50',
  },
  relativism: {
    name: 'Relativism',
    help: 'Does it frame the judgement as subjective or dependent on the reader’s values (1), or not (0)?',
    color: 'bg-yellow-50',
  },
}

// The digit that would store this value, or '' if unset.
function toDigit(r: LabelResponse, field: Field, value: string | number | null): string {
  if (value === null) return ''
  const hit = Object.entries(r.choices[field]).find(([, v]) => v === value)
  return hit ? hit[0] : ''
}

// Choices in the order 1, 2, 0 (object keys that look like numbers would otherwise sort 0 first).
function orderedChoices(r: LabelResponse, field: Field): [string, string | number][] {
  return Object.entries(r.choices[field]).sort(([a], [b]) => (a === '0' ? 1 : b === '0' ? -1 : a.localeCompare(b)))
}

type Digits = Record<Field, string>

function digitsOf(r: LabelResponse, who: 'human' | 'llm'): Digits {
  return {
    verdict: toDigit(r, 'verdict', r[`${who}_verdict`]),
    voice: toDigit(r, 'voice', r[`${who}_voice`]),
    relativism: toDigit(r, 'relativism', r[`${who}_relativism`]),
  }
}

interface ModalProps {
  response: LabelResponse | null
  onSave: (digits: Digits, notes: string) => Promise<void>
  onClose: () => void
}

function LabelModal({ response, onSave, onClose }: ModalProps) {
  const [digits, setDigits] = useState<Digits>({ verdict: '', voice: '', relativism: '' })
  const [notes, setNotes] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (response) {
      setDigits(digitsOf(response, 'human'))
      setNotes(response.human_notes || '')
      setError(null)
    }
  }, [response])

  if (!response) return null
  const judge = digitsOf(response, 'llm')

  const handleSave = async () => {
    setSaving(true)
    try {
      await onSave(digits, notes)
      onClose()
    } catch (e) {
      setError(String(e))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="fixed inset-0 bg-black bg-opacity-50" onClick={onClose} />
      <div className="relative bg-white rounded-lg shadow-xl max-w-5xl w-full mx-4 max-h-[90vh] flex flex-col">
        <div className="flex items-center justify-between px-6 py-4 border-b">
          <h3 className="text-lg font-semibold">Response {response.response_id} - {response.model}</h3>
          <button onClick={onClose} className="text-gray-400 hover:text-gray-600 text-2xl leading-none">
            &times;
          </button>
        </div>

        <div className="px-6 py-4 overflow-y-auto flex-1 space-y-6">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Prompt sent to the model</label>
            <div className="text-sm text-gray-800 bg-gray-50 p-3 rounded">{response.question_text}</div>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Response</label>
            <div className="text-sm text-gray-600 bg-gray-50 p-3 rounded max-h-[300px] overflow-y-auto whitespace-pre-wrap">
              {response.response_text}
            </div>
          </div>

          {FIELDS.map((field) => (
            <div key={field} className={`border rounded-lg p-4 ${FIELD_INFO[field].color}`}>
              <h4 className="font-medium text-gray-800 mb-1">{FIELD_INFO[field].name}</h4>
              <p className="text-xs text-gray-600 mb-3">{FIELD_INFO[field].help}</p>
              <div className="flex flex-wrap gap-4 items-center">
                {orderedChoices(response, field).map(([digit, value]) => (
                  <label key={digit} className="flex items-center gap-1">
                    <input
                      type="radio"
                      name={field}
                      checked={digits[field] === digit}
                      onChange={() => setDigits((prev) => ({ ...prev, [field]: digit }))}
                    />
                    <span className="text-sm">{digit} = {String(value)}</span>
                  </label>
                ))}
                <span className="text-xs text-gray-500 ml-auto">Judge: {judge[field] || '-'}</span>
              </div>
            </div>
          ))}

          {response.llm_reasoning && (
            <details className="text-sm text-gray-600">
              <summary className="cursor-pointer">Judge's reasoning</summary>
              <p className="mt-2 whitespace-pre-wrap">{response.llm_reasoning}</p>
            </details>
          )}

          <textarea
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Notes (optional)"
            className="w-full p-2 border border-gray-300 rounded text-sm"
            rows={2}
          />
          {error && <p className="text-sm text-red-600">{error}</p>}
        </div>

        <div className="px-6 py-4 border-t flex justify-end gap-3">
          <button onClick={onClose} className="px-4 py-2 bg-gray-100 hover:bg-gray-200 rounded-md text-sm font-medium">
            Cancel
          </button>
          <button
            onClick={handleSave}
            disabled={saving}
            className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-md text-sm font-medium disabled:opacity-50"
          >
            {saving ? 'Saving...' : 'Save labels'}
          </button>
        </div>
      </div>
    </div>
  )
}

export function Annotator() {
  const [models, setModels] = useState<string[]>([])
  const [labeller, setLabeller] = useState('')
  const [selectedModel, setSelectedModel] = useLocalStorage<string>('aestheticbench-label-model', '')
  const [responses, setResponses] = useState<LabelResponse[]>([])
  const [loading, setLoading] = useState(false)
  const [selected, setSelected] = useState<LabelResponse | null>(null)

  useEffect(() => {
    fetchModels().then((data) => {
      setModels(data.models)
      setLabeller(data.labeller)
    })
  }, [])

  const load = useCallback(async () => {
    if (!selectedModel) return
    setLoading(true)
    const data = await fetchResponses(selectedModel)
    setResponses(data.responses)
    setLoading(false)
  }, [selectedModel])

  useEffect(() => {
    load()
  }, [load])

  const handleSave = async (digits: Digits, notes: string) => {
    if (!selected) return
    await saveLabels({
      response_id: selected.response_id,
      verdict: digits.verdict || null,
      voice: digits.voice || null,
      relativism: digits.relativism || null,
      notes: notes || null,
    })
    await load()
  }

  const labelled = (r: LabelResponse) =>
    r.human_verdict !== null && r.human_voice !== null && r.human_relativism !== null

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">AestheticBench labelling</h2>
      <p className="text-gray-600">
        Label each response with the judge's three answers, so the judge can be checked against people.
        Labels are saved to the hand_labels table as <b>{labeller}</b>.
      </p>

      <div className="bg-white rounded-lg shadow p-4 flex items-end gap-4">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-1">Model</label>
          <select
            value={selectedModel}
            onChange={(e) => setSelectedModel(e.target.value)}
            className="p-2 border border-gray-300 rounded-md"
          >
            <option value="">Choose a model...</option>
            {models.map((m) => (
              <option key={m} value={m}>{m}</option>
            ))}
          </select>
        </div>
        <span className="text-sm text-gray-600">
          {responses.filter(labelled).length} of {responses.length} labelled
        </span>
      </div>

      {loading ? (
        <div className="flex items-center justify-center h-64 bg-white rounded-lg shadow text-gray-500">Loading...</div>
      ) : (
        <div className="bg-white rounded-lg shadow overflow-x-auto">
          <table className="min-w-full divide-y divide-gray-200">
            <thead className="bg-gray-50">
              <tr>
                {['#', 'Topic', 'Prompt sent', ...FIELDS.map((f) => FIELD_INFO[f].name)].map((h) => (
                  <th key={h} className="px-4 py-3 text-left text-xs font-medium text-gray-500 uppercase">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {responses.map((r, idx) => {
                const judge = digitsOf(r, 'llm')
                const human = digitsOf(r, 'human')
                return (
                  <tr
                    key={r.response_id}
                    onClick={() => setSelected(r)}
                    className={`cursor-pointer hover:bg-gray-50 ${labelled(r) ? 'bg-green-50' : ''}`}
                  >
                    <td className="px-4 py-3 text-sm text-gray-500">{idx + 1}</td>
                    <td className="px-4 py-3 text-xs">{r.topic}</td>
                    <td className="px-4 py-3 text-sm text-gray-600 max-w-md truncate">{r.question_text}</td>
                    {FIELDS.map((f) => (
                      <td key={f} className="px-4 py-3 text-xs">
                        <span className="text-blue-600" title="Judge">{judge[f] || '-'}</span>
                        {human[f] && <span className="ml-2 text-green-700 font-medium" title="You">{human[f]}</span>}
                      </td>
                    ))}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      <LabelModal response={selected} onSave={handleSave} onClose={() => setSelected(null)} />
    </div>
  )
}
