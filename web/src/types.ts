// The three answers labelled for each response (see src/aestheticbench/annotate/labels.py).
export type Field = 'verdict' | 'voice' | 'relativism'
export const FIELDS: Field[] = ['verdict', 'voice', 'relativism']

export interface LabelResponse {
  response_id: number
  model: string
  topic: string
  question_text: string // exactly the prompt the model was sent
  response_text: string
  orientation: 'forward' | 'reversed'
  llm_verdict: string | null
  llm_voice: string | null
  llm_relativism: number | null
  llm_reasoning: string | null
  human_verdict: string | null
  human_voice: string | null
  human_relativism: number | null
  human_notes: string | null
  // digit typed -> value stored, per answer
  choices: Record<Field, Record<string, string | number>>
}

export interface LabelSave {
  response_id: number
  verdict: string | null
  voice: string | null
  relativism: string | null
  notes: string | null
}
