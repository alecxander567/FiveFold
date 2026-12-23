export const isAbout = ['/about', '/about/'].includes(window.location.pathname)

export const navLinks = [
  { name: 'Home', href: '/#home' },
  { name: 'About', href: isAbout ? '/about' : '/#about' },
  { name: 'Services', href: '/#services' },
  { name: 'Projects', href: '/#projects' },
  { name: 'Team', href: '/#team' },
  { name: 'Events', href: '/#events' },
]
