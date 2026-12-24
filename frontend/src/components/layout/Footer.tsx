// src/components/layout/Footer.tsx

import { Mail, MapPin } from 'lucide-react'

import Logo from './Logo'
import { navLinks, socialLinks } from '../../navigation'

function Footer() {
  return (
    <footer className="bg-cream pb-8 pt-5">
      <div className="container-custom">
        <div className="grid grid-cols-1 gap-10 pb-10 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <Logo />

            <p className="mt-2 text-sm">
              Your vision. Our innovation.
            </p>
          </div>

          <div>
            <h3 className="mb-4 font-bold">Quick Links</h3>

            <div className="grid grid-flow-col grid-rows-3 gap-2">
              {navLinks.map((link) => (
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
                href="mailto:fivefoldsoftwaredevelopment@gmail.com"
                className="flex items-center gap-3 text-sm [overflow-wrap:anywhere] hover:text-gold"
              >
                <Mail size={17} />
                fivefoldsoftwaredevelopment@gmail.com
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