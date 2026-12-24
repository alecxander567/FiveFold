export const isContact = ['/contact', '/contact/'].includes(window.location.pathname)
export const isAbout = ['/about', '/about/'].includes(window.location.pathname)

export const navLinks = [
  { name: 'Home', href: '/#home' },
  { name: 'About', href: isAbout ? '/about' : '/#about' },
  { name: 'Services', href: '/#services' },
  { name: 'Projects', href: '/#projects' },
  { name: 'Team', href: '/#team' },
  { name: 'Events', href: '/#events' },
]

// Replace these URLs with FiveFold's official social media profiles.
export const socialLinks = [
  { name: 'GitHub', href: 'https://github.com', label: 'GH' },
  { name: 'Facebook', href: 'https://facebook.com', label: 'f' },
  { name: 'Instagram', href: 'https://instagram.com', label: 'IG' },
  { name: 'LinkedIn', href: 'https://linkedin.com', label: 'in' },
  { name: 'YouTube', href: 'https://youtube.com', label: '▶' },
]
