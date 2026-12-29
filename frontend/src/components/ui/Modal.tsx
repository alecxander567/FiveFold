// src/components/ui/Modal.tsx

import { useEffect, useId, useState } from 'react'
import type { ReactNode } from 'react'
import { X } from 'lucide-react'

interface ModalProps {
  title: string
  eyebrow?: string
  onClose: () => void
  children: ReactNode
  footer?: ReactNode
  size?: 'sm' | 'md' | 'lg' | 'xl'
}

const sizeClasses = {
  sm: 'max-w-md',
  md: 'max-w-xl',
  lg: 'max-w-3xl',
  xl: 'max-w-5xl',
}

function Modal({ title, eyebrow, onClose, children, footer, size = 'md' }: ModalProps) {
  const titleId = useId()
  const [hasScrolled, setHasScrolled] = useState(false)

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  useEffect(() => {
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      document.body.style.overflow = previousOverflow
    }
  }, [])

  return (
    <div
      className="modal-backdrop fixed inset-0 z-[100] flex items-start justify-center bg-dark/60 p-4 backdrop-blur-sm md:items-center"
      onClick={onClose}
      role="presentation"
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        className={`modal-panel relative flex min-w-0 max-h-[calc(100dvh-2rem)] w-full ${sizeClasses[size]} flex-col rounded-2xl border border-border bg-light p-4 sm:p-6 shadow-2xl`}
        onClick={(event) => event.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Close"
          className="absolute right-4 top-4 rounded-full p-1 text-secondary transition-colors hover:bg-cream hover:text-dark"
        >
          <X size={20} />
        </button>

        <header className="mb-5 shrink-0 pr-8">
          {eyebrow && <p className="section-label">{eyebrow}</p>}
          <h2 id={titleId} className="text-2xl font-bold tracking-tight">
            {title}
          </h2>
        </header>

        <div
          className={`modal-scroll min-h-0 flex-1 overflow-y-auto pr-1 ${
            hasScrolled ? 'is-scrolled' : ''
          }`}
          onScroll={(event) => {
            if (!hasScrolled && event.currentTarget.scrollTop > 0) setHasScrolled(true)
          }}
        >
          {children}
        </div>

        {footer && (
          <footer className="mt-4 shrink-0 border-t border-border pt-4">{footer}</footer>
        )}
      </div>
    </div>
  )
}

export default Modal
