// src/lib/types.ts

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}
