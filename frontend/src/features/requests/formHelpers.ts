// src/features/requests/formHelpers.ts
// Shared helpers for the public request form and the workspace review view.

import type { PublicQuestion, QuestionType } from './types'

export function buildFeatureDetails(question: PublicQuestion | null, selected: string[]): string {
  if (!question || selected.length === 0) return ''
  return question.options
    .filter((option) => selected.includes(option.value) && option.description)
    .map((option) => `• ${option.label}: ${option.description}`)
    .join('\n')
}

export function isUnknownRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export function formatAnswer(
  questionType: QuestionType | null,
  answer: unknown,
  options: { value: string; label: string }[] = [],
): string {
  if (answer === null || answer === undefined || answer === '') return '—'
  const optionLabel = (value: string) =>
    options.find((option) => option.value === value)?.label ?? value
  if (Array.isArray(answer)) {
    return answer.map((item) => optionLabel(String(item))).join(', ')
  }
  if (typeof answer === 'boolean') return answer ? 'Yes' : 'No'
  if (questionType === 'single_choice') return optionLabel(String(answer))
  return String(answer)
}
