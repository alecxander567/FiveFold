import { useState, type FormEvent } from 'react'
import { ArrowUpRight, CalendarDays, Clock, Mail, MapPin } from 'lucide-react'
import building from '../assets/contact.png'
import { socialLinks } from '../navigation'
import './Contact.css'

const email = 'fivefoldsoftwaredevelopment@gmail.com'
const details = [
  { icon: Mail, title: 'Email Us', value: <a className="[overflow-wrap:anywhere]" href={`mailto:${email}`}>{email}</a> },
  { icon: MapPin, title: 'Location', value: 'Davao City, Philippines' },
  { icon: Clock, title: 'Response Time', value: 'Usually within 1 business day' },
]

function SocialIcon({ name, label }: { name: string; label: string }) {
  if (name === 'Instagram') {
    return (
      <svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
        <rect x="2" y="2" width="20" height="20" rx="6" />
        <circle cx="12" cy="12" r="4.5" />
        <circle cx="18" cy="6" r="0.5" />
      </svg>
    )
  }
  if (name === 'GitHub') {
    return (
      <svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
        <path d="M12 1a11 11 0 0 0-3.5 21.43c.55.1.75-.24.75-.53v-2.05c-3.06.66-3.7-1.3-3.7-1.3-.5-1.27-1.22-1.61-1.22-1.61-1-.69.08-.67.08-.67 1.11.08 1.69 1.14 1.69 1.14.98 1.68 2.57 1.19 3.2.91.1-.71.39-1.19.7-1.46-2.44-.28-5.01-1.22-5.01-5.44 0-1.2.43-2.18 1.13-2.95-.11-.28-.49-1.4.11-2.91 0 0 .92-.3 3.02 1.13a10.5 10.5 0 0 1 5.5 0c2.1-1.43 3.02-1.13 3.02-1.13.6 1.51.22 2.63.11 2.91.7.77 1.13 1.75 1.13 2.95 0 4.23-2.57 5.16-5.02 5.43.4.34.75 1.01.75 2.04v3.01c0 .29.2.64.76.53A11 11 0 0 0 12 1Z" />
      </svg>
    )
  }
  return <span className="text-2xl font-black">{label}</span>
}

function InquiryForm() {
  const [showDates, setShowDates] = useState(false)
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')

  function prepareEmail(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const subject = `Project inquiry — ${data.get('type')}`
    const body = [
      `From: ${data.get('name')} <${data.get('email')}>`,
      `Project type: ${data.get('type')}`,
      `Budget: ${data.get('budget') || 'Undecided'}`,
      `Timeline: ${start ? start + ' to ' + end : 'Flexible'}`,
      '',
      data.get('details'),
    ].join('\r\n')
    window.location.href = `mailto:${email}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}`
  }

  return (
    <form onSubmit={prepareEmail} className="inquiry grid min-w-0 gap-x-5 gap-y-6 rounded-3xl bg-[#fcf6ef] p-5 shadow-[0_16px_60px_#42281520] sm:grid-cols-2 sm:p-8 2xl:p-10">
      <div className="col-span-full mb-2">
        <h2 className="text-3xl font-bold tracking-tight 2xl:text-4xl">Send Us a Message</h2>
        <p className="mt-2 text-secondary">Fill in the details below and we’ll get back to you soon.</p>
      </div>
      <label><span>Full Name</span>
        <input required name="name" autoComplete="name" placeholder="Your name" pattern=".*\S.*" />
      </label>
      <label><span>Email Address</span>
        <input required name="email" type="email" autoComplete="email" placeholder="you@example.com" />
      </label>
      <label className="col-span-full"><span>Project Type</span>
        <select required name="type" defaultValue="">
          <option value="" disabled>Select a project type</option>
          <option>Web Development</option>
          <option>Mobile App Development</option>
          <option>UI/UX Design</option>
          <option>Custom Software</option>
          <option>Other</option>
        </select>
      </label>
      <label className="col-span-full"><span>Project Details</span>
        <textarea required name="details" rows={3} placeholder="Tell us about your idea, goals, and requirements..." />
      </label>
      <label>Estimated Budget
        <select name="budget" defaultValue="">
          <option value="">Select a range</option>
          <option>Under ₱25,000</option>
          <option>₱25,000 – ₱49,999</option>
          <option>₱50,000 – ₱99,999</option>
          <option>₱100,000+</option>
        </select>
      </label>
      <fieldset className="min-w-0">
        <legend className="font-semibold">Expected Timeline</legend>
        {showDates ? (
          <div className="grid gap-2">
            <label>Start date
              <input type="date" required value={start} max={end} onChange={e => setStart(e.target.value)} />
            </label>
            <label>End date
              <input type="date" required value={end} min={start} onChange={e => setEnd(e.target.value)} />
            </label>
            <button type="button" className="text-sm underline" onClick={() => { setStart(''); setEnd(''); setShowDates(false) }}>Clear dates</button>
          </div>
        ) : (
          <button type="button" className="date-trigger flex items-center gap-2 text-secondary" onClick={() => setShowDates(true)}>
            <CalendarDays size={19} /> Select a date range
          </button>
        )}
      </fieldset>
      <div className="col-span-full mt-2 text-center">
        <button className="btn-primary w-full" type="submit">Send Message <ArrowUpRight size={18} /></button>
        <p className="mt-2 text-xs text-secondary">Opens your email app to review and send.</p>
      </div>
    </form>
  )
}

export default function Contact() {
  return (
    <main className="contact-page min-h-screen pb-16 pt-28 lg:pt-32">
      <div className="container-custom grid items-center gap-10 xl:grid-cols-[1.23fr_1fr] 2xl:gap-14">
        <div className="grid items-center gap-6 md:grid-cols-[1.37fr_1fr]">
          <div>
            <p className="section-label mb-7 text-[#805c3b]">Get in touch</p>
            <h1 className="text-[clamp(3rem,4.4vw,4.5rem)] font-bold leading-[1.1] tracking-[-0.055em]">
              Let’s Talk
              <span className="block text-[0.78em] text-[#976a44]">About Your Idea</span>
            </h1>
            <p className="mt-5 leading-relaxed text-secondary 2xl:text-lg">Have a project in mind? Tell us what you need, and let’s build a solution together.</p>
            <dl className="my-10 grid gap-5">
              {details.map(({ icon: Icon, title, value }) => (
                <div key={title} className="grid grid-cols-[auto_1fr] items-center gap-x-5">
                  <dt className="contents">
                    <span className="row-span-2 grid size-14 place-items-center rounded-2xl bg-gold/10 text-gold 2xl:size-16"><Icon size={28} /></span>
                    <span className="self-end font-bold">{title}</span>
                  </dt>
                  <dd className="self-start text-secondary">{value}</dd>
                </div>
              ))}
            </dl>
            <div className="flex gap-4">
              {socialLinks.filter(link => link.name !== 'YouTube').map(link => (
                <a key={link.name} href={link.href} aria-label={link.name} className="grid size-11 place-items-center rounded-xl bg-gold/10 hover:bg-sand">
                  <SocialIcon name={link.name} label={link.label} />
                </a>
              ))}
            </div>
          </div>
          <img src={building} alt="" className="h-60 w-full rounded-3xl object-cover object-[65%_42%] md:h-full md:max-h-[630px]" />
        </div>
        <InquiryForm />
      </div>
    </main>
  )
}
