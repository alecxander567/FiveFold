// src/components/layout/Navbar.tsx

import { useState } from 'react'
import { ArrowUpRight, Menu, X } from 'lucide-react'

const navLinks = [
  { name: 'Home', href: '#home' },
  { name: 'About', href: '#about' },
  { name: 'Services', href: '#services' },
  { name: 'Projects', href: '#projects' },
  { name: 'Team', href: '#team' },
  { name: 'Events', href: '#events' },
]

function Navbar() {
  const [isOpen, setIsOpen] = useState(false)
  const [activeLink, setActiveLink] = useState('Home')

  return (
    <header className="relative z-50">
      <div className="container-custom flex h-20 items-center justify-between">
        <a
          href="#home"
          className="text-4xl font-extrabold tracking-[-0.07em]"
        >
          fivefold.
        </a>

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

        <a href="#contact" className="btn-primary hidden lg:inline-flex">
          Let's Talk
          <ArrowUpRight size={17} />
        </a>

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

          <a
            href="#contact"
            className="btn-primary"
            onClick={() => setIsOpen(false)}
          >
            Let's Talk
            <ArrowUpRight size={17} />
          </a>
        </nav>
      )}
    </header>
  )
}

export default Navbar