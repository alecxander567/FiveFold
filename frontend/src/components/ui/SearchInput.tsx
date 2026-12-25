// src/components/ui/SearchInput.tsx
// Shared search input with a left icon, used by workspace panels.

import { Search } from 'lucide-react'

interface SearchInputProps {
  value: string
  onChange: (value: string) => void
  placeholder?: string
  ariaLabel?: string
}

function SearchInput({
  value,
  onChange,
  placeholder = 'Search…',
  ariaLabel,
}: SearchInputProps) {
  return (
    <div className="relative">
      <Search
        size={15}
        aria-hidden="true"
        className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-secondary"
      />
      <input
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        aria-label={ariaLabel ?? placeholder}
        className="rounded-lg border border-border bg-white py-2 pl-9 pr-3 text-sm"
      />
    </div>
  )
}

export default SearchInput
