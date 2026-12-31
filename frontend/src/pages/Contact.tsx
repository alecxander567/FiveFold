import { useEffect, useState, type FormEvent } from 'react'
import { ArrowUpRight, CalendarDays, Clock, Mail, MapPin } from 'lucide-react'
import building from '../assets/contact.png'
import { socialLinks } from '../navigation'
import LoadingOverlay from '../components/ui/LoadingOverlay'
import SubmitStatusModal from '../components/ui/SubmitStatusModal'
import MultiChoiceDropdown from '../features/requests/MultiChoiceDropdown'
import { publicFormsApi } from '../features/requests/api'
import { buildFeatureDetails } from '../features/requests/formHelpers'
import type { PublicQuestion } from '../features/requests/types'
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
  const [name, setName] = useState('')
  const [emailValue, setEmailValue] = useState('')
  const [projectType, setProjectType] = useState('')
  const [budget, setBudget] = useState('')
  const [detailsValue, setDetailsValue] = useState('')
  const [featuresQuestion, setFeaturesQuestion] = useState<PublicQuestion | null>(null)
  const [selectedFeatures, setSelectedFeatures] = useState<string[]>([])
  const [lastAutoFill, setLastAutoFill] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [modal, setModal] = useState<{ status: 'success' | 'error'; message: string } | null>(
    null,
  )

  useEffect(() => {
    let active = true
    publicFormsApi
      .getSiteForm()
      .then((form) => {
        if (!active) return
        const question = form.questions.find((item) => item.key === 'features')
        if (question) setFeaturesQuestion(question)
      })
      .catch(() => {
        // The dropdown stays hidden if the form is not reachable.
      })
    return () => {
      active = false
    }
  }, [])

  function handleFeaturesChange(values: string[]) {
    setSelectedFeatures(values)
    const autoText = buildFeatureDetails(featuresQuestion, values)
    if (detailsValue.trim() === '' || detailsValue === lastAutoFill) {
      setDetailsValue(autoText)
      setLastAutoFill(autoText)
    }
  }

  function resetForm() {
    setName('')
    setEmailValue('')
    setProjectType('')
    setBudget('')
    setDetailsValue('')
    setSelectedFeatures([])
    setLastAutoFill('')
    setStart('')
    setEnd('')
    setShowDates(false)
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmitting(true)
    try {
      const answers: Record<string, unknown> = {
        project_type: projectType,
        project_details: detailsValue,
      }
      if (selectedFeatures.length > 0) answers.features = selectedFeatures
      if (budget) answers.estimated_budget = budget
      if (start) answers.timeline_start = start
      if (end) answers.timeline_end = end
      await publicFormsApi.submitSiteForm({
        submitted_name: name,
        submitted_email: emailValue,
        answers,
      })
      resetForm()
      setModal({ status: 'success', message: 'Your email has been submitted.' })
    } catch (err) {
      setModal({
        status: 'error',
        message:
          err instanceof Error ? err.message : 'Could not send your email. Please try again.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
    <form onSubmit={handleSubmit} className="inquiry grid min-w-0 grid-cols-1 gap-x-5 gap-y-6 rounded-3xl bg-[#fcf6ef] p-5 shadow-[0_16px_60px_#42281520] sm:grid-cols-2 sm:p-8 2xl:p-10">
      <div className="col-span-full mb-2">
        <h2 className="text-3xl font-bold tracking-tight 2xl:text-4xl">Send Us an Email</h2>
        <p className="mt-2 text-secondary">Fill in the details below and we’ll get back to you soon.</p>
      </div>
      <label><span>Full Name</span>
        <input required name="name" autoComplete="name" placeholder="Your name" pattern=".*\S.*" value={name} onChange={(event) => setName(event.target.value)} />
      </label>
      <label><span>Email Address</span>
        <input required name="email" type="email" autoComplete="email" placeholder="you@example.com" value={emailValue} onChange={(event) => setEmailValue(event.target.value)} />
      </label>
      <label className="col-span-full"><span>Project Type</span>
        <select required name="type" value={projectType} onChange={(event) => setProjectType(event.target.value)}>
          <option value="" disabled>Select a project type</option>
          <option value="website">Web Development</option>
          <option value="mobile_app">Mobile App Development</option>
          <option value="ui_ux">UI/UX Design</option>
          <option value="software">Custom Software</option>
          <option value="other">Other</option>
        </select>
      </label>
      {featuresQuestion && (
        <div className="col-span-full">
          <span className="block font-semibold">{featuresQuestion.label}</span>
          <MultiChoiceDropdown
            options={featuresQuestion.options}
            selected={selectedFeatures}
            onChange={handleFeaturesChange}
            placeholder="Select project requirements (optional)"
          />
          <p className="mt-1 text-xs text-secondary">
            You can always type more manually in the project details field for more features you
            need.
          </p>
        </div>
      )}
      <label className="col-span-full"><span>Project Details</span>
        <textarea required name="details" rows={3} placeholder="Tell us about your idea, goals, and requirements..." value={detailsValue} onChange={(event) => setDetailsValue(event.target.value)} />
        {lastAutoFill && detailsValue === lastAutoFill && (
          <span className="mt-1 block text-xs font-normal text-secondary">
            Filled from your selected features. You can edit this text.
          </span>
        )}
      </label>
      <label>Estimated Budget
        <select name="budget" value={budget} onChange={(event) => setBudget(event.target.value)}>
          <option value="">Select a range</option>
          <option value="under_25k">Under ₱25,000</option>
          <option value="25k_50k">₱25,000 – ₱49,999</option>
          <option value="50k_100k">₱50,000 – ₱99,999</option>
          <option value="100k_plus">₱100,000+</option>
        </select>
      </label>
      <fieldset className="min-w-0">
        <legend className="font-semibold">Expected Timeline</legend>
        {showDates ? (
          <div className="grid gap-2">
            <label>Start date
              <input type="date" required value={start} max={end || undefined} onChange={e => setStart(e.target.value)} />
            </label>
            <label>End date
              <input type="date" required value={end} min={start || undefined} onChange={e => setEnd(e.target.value)} />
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
        <button className="btn-primary w-full" type="submit" disabled={submitting}>
          {submitting ? 'Submitting…' : <>Submit Project Requirements <ArrowUpRight size={18} /></>}
        </button>
        <p className="mt-2 text-xs text-secondary">We’ll get back to you soon.</p>
      </div>
    </form>
    {submitting && <LoadingOverlay message="Submitting your email…" />}
    {!submitting && modal && (
      <SubmitStatusModal
        status={modal.status}
        message={modal.message}
        onClose={() => setModal(null)}
      />
    )}
    </>
  )
}

export default function Contact() {
  return (
    <main className="contact-page min-h-screen overflow-x-clip pb-16 pt-28 lg:pt-32">
      <div className="container-custom grid items-start gap-10 xl:grid-cols-[minmax(0,1.23fr)_minmax(0,1fr)] 2xl:gap-14">
        <div className="grid min-w-0 items-center gap-6 md:grid-cols-[minmax(0,1.37fr)_minmax(0,1fr)] xl:items-start">
          <div className="min-w-0">
            <p className="section-label mb-7 text-[#805c3b]">Get in touch</p>
            <h1 className="text-[clamp(2.5rem,9vw,4.5rem)] font-bold leading-[1.1] tracking-[-0.055em] break-words xl:text-[clamp(3rem,4.4vw,4.5rem)]">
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
          <img src={building} alt="" className="h-60 w-full min-w-0 rounded-3xl object-cover object-[65%_42%] md:h-full md:max-h-[630px]" />
        </div>
        <div className="min-w-0">
          <InquiryForm />
        </div>
      </div>
    </main>
  )
}
