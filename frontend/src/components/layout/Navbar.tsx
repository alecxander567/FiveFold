// src/components/layout/Navbar.tsx

import { useState } from 'react'
import { ArrowUpRight, Menu, X } from 'lucide-react'

import Logo from './Logo'
import { isAbout, isContact, navLinks } from '../../navigation'

interface NavbarProps {
  onWorkspaceClick: () => void
  isAuthenticated: boolean
}

function Navbar({ onWorkspaceClick, isAuthenticated }: NavbarProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [activeLink, setActiveLink] = useState(
    navLinks.find((link) => link.href === window.location.pathname + window.location.hash)?.name ??
      (isContact ? '' : 'Home'),
  )
  const workspaceLabel = isAuthenticated ? 'Workspace' : 'Sign in'

  return (
    <header className={isAbout ? 'relative z-50' : 'absolute inset-x-0 top-0 z-50'}>
      <div className="container-custom flex h-20 items-center justify-between">
        <Logo />

        <nav className="hidden items-center gap-10 lg:flex">
          {navLinks.map((link) => (
            <a
              key={link.name}
              href={link.href}
              onClick={() => setActiveLink(link.name)}
              className={`relative py-2 text-sm font-semibold transition-colors hover:text-gold ${
                activeLink === link.name
                  ? 'after:absolute after:bottom-0 after:left-0 after:h-[1.5px] after:w-full after:bg-dark'
                  : ''
              }`}
            >
              {link.name}
            </a>
          ))}
        </nav>

        <div className="hidden items-center gap-5 lg:flex">
          <button
            type="button"
            onClick={onWorkspaceClick}
            className="text-sm font-semibold transition-colors hover:text-gold"
          >
            {workspaceLabel}
          </button>
          <a href="/contact" className="btn-primary">
            Let's Talk
            <ArrowUpRight size={17} />
          </a>
        </div>

        <button
          type="button"
          className="lg:hidden"
          onClick={() => setIsOpen(!isOpen)}
          aria-label="Toggle navigation"
          aria-expanded={isOpen}
        >
          {isOpen ? <X size={28} /> : <Menu size={28} />}
        </button>
      </div>

      {isOpen && (
        <nav className="absolute left-0 top-full flex w-full flex-col gap-5 border-t border-border bg-cream px-6 py-8 shadow-lg lg:hidden">
          {navLinks.map((link) => (
            <a
              key={link.name}
              href={link.href}
              className="font-semibold hover:text-gold"
              onClick={() => {
                setActiveLink(link.name)
                setIsOpen(false)
              }}
            >
              {link.name}
            </a>
          ))}

          <button
            type="button"
            onClick={() => {
              onWorkspaceClick()
              setIsOpen(false)
            }}
            className="text-left font-semibold hover:text-gold"
          >
            {workspaceLabel}
          </button>

          <a href="/contact" className="btn-primary" onClick={() => setIsOpen(false)}>
            Let's Talk
            <ArrowUpRight size={17} />
          </a>
        </nav>
      )}
    </header>
  )
}

export default Navbar
