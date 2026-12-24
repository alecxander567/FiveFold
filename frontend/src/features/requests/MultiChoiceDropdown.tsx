// src/features/requests/MultiChoiceDropdown.tsx
// Optional multi-select dropdown used for project requirements (features).

import { useState } from 'react'
import { ChevronDown } from 'lucide-react'

import type { QuestionOption } from './types'

interface MultiChoiceDropdownProps {
  options: QuestionOption[]
  selected: string[]
  onChange: (values: string[]) => void
  placeholder?: string
}

function MultiChoiceDropdown({
  options,
  selected,
  onChange,
  placeholder = 'Select options',
}: MultiChoiceDropdownProps) {
  const [open, setOpen] = useState(false)

  function toggle(value: string) {
    if (selected.includes(value)) {
      onChange(selected.filter((item) => item !== value))
    } else {
      onChange([...selected, value])
    }
  }

  const summary =
    selected.length === 0
      ? placeholder
      : options
          .filter((option) => selected.includes(option.value))
          .map((option) => option.label)
          .join(', ')

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        className="flex min-h-12 w-full items-center justify-between gap-2 rounded-xl border border-[#bfb6ad] bg-white px-3.5 py-2.5 text-left font-normal"
      >
        <span className={`min-w-0 flex-1 truncate ${selected.length === 0 ? 'text-secondary' : ''}`}>
          {summary}
        </span>
        <ChevronDown
          size={18}
          className={`shrink-0 transition-transform ${open ? 'rotate-180' : ''}`}
        />
      </button>

      {open && (
        <div className="feature-option-list absolute left-0 right-0 z-30 mt-1 max-h-56 overflow-y-auto rounded-xl border border-border bg-light p-2 shadow-xl">
          {options.length === 0 && (
            <p className="p-2 text-sm text-secondary">No options available.</p>
          )}
          {options.map((option) => (
            <label
              key={option.value}
              className="feature-option flex cursor-pointer items-start gap-2 rounded-lg p-2 text-sm font-normal hover:bg-cream"
            >
              <input
                type="checkbox"
                checked={selected.includes(option.value)}
                onChange={() => toggle(option.value)}
              />
              <span className="block">
                <span className="block font-semibold">{option.label}</span>
                {option.description && (
                  <span className="block text-xs text-secondary">{option.description}</span>
                )}
              </span>
            </label>
          ))}
        </div>
      )}
    </div>
  )
}

export default MultiChoiceDropdown
