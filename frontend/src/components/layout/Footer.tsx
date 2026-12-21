// src/components/layout/Footer.tsx

import { Mail, MapPin } from 'lucide-react'

const quickLinks = [
  { name: 'Home', href: '#home' },
  { name: 'About', href: '#about' },
  { name: 'Services', href: '#services' },
  { name: 'Projects', href: '#projects' },
  { name: 'Team', href: '#team' },
  { name: 'Events', href: '#events' },
]

// Replace these URLs with FiveFold's official social media profiles.
const socialLinks = [
  { name: 'GitHub', href: 'https://github.com', label: 'GH' },
  { name: 'Facebook', href: 'https://facebook.com', label: 'f' },
  { name: 'Instagram', href: 'https://instagram.com', label: 'IG' },
  { name: 'LinkedIn', href: 'https://linkedin.com', label: 'in' },
  { name: 'YouTube', href: 'https://youtube.com', label: '▶' },
]

function Footer() {
  return (
    <footer className="bg-cream pb-8 pt-5">
      <div className="container-custom">
        <div className="grid grid-cols-1 gap-10 pb-10 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <a
              href="#home"
              className="text-4xl font-extrabold tracking-[-0.07em]"
            >
              fivefold.
            </a>

            <p className="mt-2 text-sm">
              Your vision. Our innovation.
            </p>
          </div>

          <div>
            <h3 className="mb-4 font-bold">Quick Links</h3>

            <div className="grid grid-flow-col grid-rows-3 gap-2">
              {quickLinks.map((link) => (
                <a
                  key={link.name}
                  href={link.href}
                  className="text-sm transition-colors hover:text-gold"
                >
                  {link.name}
                </a>
              ))}
            </div>
          </div>

          <div>
            <h3 className="mb-4 font-bold">Get in Touch</h3>

            <div className="space-y-4">
              <a
                href="mailto:hello@fivefold.dev"
                className="flex items-center gap-3 text-sm hover:text-gold"
              >
                <Mail size={17} />
                hello@fivefold.dev
              </a>

              <p className="flex items-center gap-3 text-sm">
                <MapPin size={17} />
                Davao City, Philippines
              </p>
            </div>
          </div>

          <div>
            <h3 className="mb-4 font-bold">Follow Us</h3>

            <div className="flex gap-3">
              {socialLinks.map((social) => (
                <a
                  key={social.name}
                  href={social.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  aria-label={social.name}
                  className="flex size-8 items-center justify-center rounded-lg bg-dark text-xs font-bold text-cream transition-all duration-300 hover:-translate-y-1 hover:bg-gold"
                >
                  {social.label}
                </a>
              ))}
            </div>
          </div>
        </div>

        <div className="flex flex-col items-center justify-between gap-4 border-t border-dark/20 pt-5 text-sm md:flex-row">
          <p>
            © {new Date().getFullYear()} FiveFold. All rights reserved.
          </p>

          <div className="flex gap-8">
            <a href="/privacy-policy" className="hover:text-gold">
              Privacy Policy
            </a>

            <a href="/terms" className="hover:text-gold">
              Terms of Use
            </a>
          </div>
        </div>
      </div>
    </footer>
  )
}

export default Footer