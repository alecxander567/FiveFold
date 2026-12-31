// src/pages/RequestLink.tsx
// Public request form opened from a secure link generated in the workspace.
// Uses the same Let's Talk visual design and renders the link's template questions.

import { useEffect, useState, type FormEvent } from 'react'
import { ArrowUpRight, CalendarDays } from 'lucide-react'
import building from '../assets/contact.png'

import LoadingOverlay from '../components/ui/LoadingOverlay'
import SubmitStatusModal from '../components/ui/SubmitStatusModal'
import MultiChoiceDropdown from '../features/requests/MultiChoiceDropdown'
import { publicFormsApi } from '../features/requests/api'
import { buildFeatureDetails } from '../features/requests/formHelpers'
import type { PublicLinkForm, PublicQuestion } from '../features/requests/types'
import './Contact.css'

interface RequestLinkProps {
  token: string
}

function labelClass(question: PublicQuestion) {
  const fullWidth =
    question.question_type === 'long_text' ||
    question.question_type === 'multiple_choice' ||
    question.key === 'project_type'
  return fullWidth ? 'col-span-full' : ''
}

function RequestLink({ token }: RequestLinkProps) {
  const [form, setForm] = useState<PublicLinkForm | null>(null)
  const [loading, setLoading] = useState(true)
  const [unavailable, setUnavailable] = useState('')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [answers, setAnswers] = useState<Record<string, unknown>>({})
  const [lastAutoFill, setLastAutoFill] = useState('')
  const [showDates, setShowDates] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [modal, setModal] = useState<{ status: 'success' | 'error'; message: string } | null>(
    null,
  )

  useEffect(() => {
    let active = true
    publicFormsApi
      .getLinkForm(token)
      .then((loaded) => {
        if (!active) return
        setForm(loaded)
        const initial: Record<string, unknown> = {}
        loaded.questions.forEach((question) => {
          initial[question.key] = question.question_type === 'multiple_choice' ? [] : ''
        })
        setAnswers(initial)
        setUnavailable('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setUnavailable(
          err instanceof Error ? err.message : 'This form link is no longer available.',
        )
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [token])

  function setAnswer(key: string, value: unknown) {
    setAnswers((current) => ({ ...current, [key]: value }))
  }

  function handleMultiChange(question: PublicQuestion, values: string[]) {
    const next = { ...answers, [question.key]: values }
    const detailsQuestion = form?.questions.find((item) => item.key === 'project_details')
    const canAutoFill =
      detailsQuestion &&
      (question.key === 'features' || question.options.some((option) => option.description))
    if (canAutoFill) {
      const autoText = buildFeatureDetails(question, values)
      const currentDetails = typeof answers.project_details === 'string' ? answers.project_details : ''
      if (autoText && (currentDetails.trim() === '' || currentDetails === lastAutoFill)) {
        next.project_details = autoText
        setLastAutoFill(autoText)
      }
    }
    setAnswers(next)
  }

  function buildPayloadAnswers(): Record<string, unknown> {
    if (!form) return {}
    const payload: Record<string, unknown> = {}
    form.questions.forEach((question) => {
      const value = answers[question.key]
      if (question.question_type === 'multiple_choice') {
        if (Array.isArray(value) && value.length > 0) payload[question.key] = value
        return
      }
      if (question.question_type === 'yes_no') {
        if (value === 'yes') payload[question.key] = true
        if (value === 'no') payload[question.key] = false
        return
      }
      if (typeof value === 'string' && value.trim() !== '') {
        payload[question.key] = value.trim()
      }
    })
    return payload
  }

  function resetForm() {
    setName('')
    setEmail('')
    setLastAutoFill('')
    setShowDates(false)
    if (!form) return
    const initial: Record<string, unknown> = {}
    form.questions.forEach((question) => {
      initial[question.key] = question.question_type === 'multiple_choice' ? [] : ''
    })
    setAnswers(initial)
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!form) return
    const missingRequired = form.questions.find((question) => {
      if (!question.is_required) return false
      const value = answers[question.key]
      if (Array.isArray(value)) return value.length === 0
      return typeof value !== 'string' || value.trim() === ''
    })
    if (missingRequired) {
      setModal({ status: 'error', message: `${missingRequired.label} is required.` })
      return
    }
    setSubmitting(true)
    try {
      await publicFormsApi.submitLinkForm(token, {
        submitted_name: name,
        submitted_email: email,
        answers: buildPayloadAnswers(),
      })
      resetForm()
      setModal({ status: 'success', message: 'Your email has been submitted.' })
    } catch (err) {
      setModal({
        status: 'error',
        message: err instanceof Error ? err.message : 'Could not send your request. Please try again.',
      })
    } finally {
      setSubmitting(false)
    }
  }

  function renderQuestion(question: PublicQuestion) {
    const value = answers[question.key]
    const wrapperClass = labelClass(question)
    const label = (
      <>
        {question.is_required ? <span>{question.label}</span> : question.label}
      </>
    )

    if (question.question_type === 'multiple_choice') {
      const selected = Array.isArray(value) ? value.map(String) : []
      return (
        <div key={question.key} className={wrapperClass}>
          <span className="block font-semibold">
            {question.label}
            {question.is_required ? ' *' : ''}
          </span>
          <MultiChoiceDropdown
            options={question.options}
            selected={selected}
            onChange={(values) => handleMultiChange(question, values)}
            placeholder="Select options (optional)"
          />
          {question.help_text && (
            <p className="mt-1 text-xs text-secondary">{question.help_text}</p>
          )}
        </div>
      )
    }

    if (question.question_type === 'long_text') {
      return (
        <label key={question.key} className={wrapperClass}>
          {label}
          <textarea
            rows={3}
            required={question.is_required}
            maxLength={question.validation.max_length}
            placeholder={question.help_text || undefined}
            value={typeof value === 'string' ? value : ''}
            onChange={(event) => setAnswer(question.key, event.target.value)}
          />
          {question.key === 'project_details' &&
            lastAutoFill &&
            value === lastAutoFill && (
              <span className="mt-1 block text-xs font-normal text-secondary">
                Filled from your selected features. You can edit this text.
              </span>
            )}
        </label>
      )
    }

    if (question.question_type === 'single_choice') {
      return (
        <label key={question.key} className={wrapperClass}>
          {label}
          <select
            required={question.is_required}
            value={typeof value === 'string' ? value : ''}
            onChange={(event) => setAnswer(question.key, event.target.value)}
          >
            <option value="" disabled={question.is_required}>
              {question.is_required ? 'Select an option' : 'Select (optional)'}
            </option>
            {question.options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
          {question.help_text && (
            <span className="mt-1 block text-xs font-normal text-secondary">{question.help_text}</span>
          )}
        </label>
      )
    }

    if (question.question_type === 'yes_no') {
      return (
        <label key={question.key} className={wrapperClass}>
          {label}
          <select
            required={question.is_required}
            value={typeof value === 'string' ? value : ''}
            onChange={(event) => setAnswer(question.key, event.target.value)}
          >
            <option value="" disabled={question.is_required}>
              Select yes or no
            </option>
            <option value="yes">Yes</option>
            <option value="no">No</option>
          </select>
        </label>
      )
    }

    const isDate = question.validation.format === 'date'
    return (
      <label key={question.key} className={wrapperClass}>
        {label}
        <input
          type={isDate ? 'date' : 'text'}
          required={question.is_required}
          maxLength={isDate ? undefined : question.validation.max_length}
          placeholder={!isDate ? question.help_text || undefined : undefined}
          value={typeof value === 'string' ? value : ''}
          onChange={(event) => setAnswer(question.key, event.target.value)}
        />
      </label>
    )
  }

  const hasTimelineRange = Boolean(
    form?.questions.some((question) => question.key === 'timeline_start') &&
      form?.questions.some((question) => question.key === 'timeline_end'),
  )
  const startDate = typeof answers.timeline_start === 'string' ? answers.timeline_start : ''
  const endDate = typeof answers.timeline_end === 'string' ? answers.timeline_end : ''

  function renderTimelineRange() {
    return (
      <fieldset key="expected-timeline" className="min-w-0">
        <legend className="font-semibold">Expected Timeline</legend>
        {showDates ? (
          <div className="grid gap-2">
            <label>
              Start date
              <input
                type="date"
                required
                value={startDate}
                max={endDate || undefined}
                onChange={(event) => setAnswer('timeline_start', event.target.value)}
              />
            </label>
            <label>
              End date
              <input
                type="date"
                required
                value={endDate}
                min={startDate || undefined}
                onChange={(event) => setAnswer('timeline_end', event.target.value)}
              />
            </label>
            <button
              type="button"
              className="text-sm underline"
              onClick={() => {
                setAnswer('timeline_start', '')
                setAnswer('timeline_end', '')
                setShowDates(false)
              }}
            >
              Clear dates
            </button>
          </div>
        ) : (
          <button
            type="button"
            className="date-trigger flex items-center gap-2 text-secondary"
            onClick={() => setShowDates(true)}
          >
            <CalendarDays size={19} /> Select a date range
          </button>
        )}
      </fieldset>
    )
  }

  function renderFormQuestions() {
    if (!form) return null
    return form.questions.map((question) => {
      if (
        hasTimelineRange &&
        (question.key === 'timeline_start' || question.key === 'timeline_end')
      ) {
        return question.key === 'timeline_start' ? renderTimelineRange() : null
      }
      return renderQuestion(question)
    })
  }

  return (
    <main className="contact-page min-h-screen overflow-x-clip pb-16 pt-28 lg:pt-32">
      <div className="container-custom grid items-center gap-10 xl:grid-cols-[minmax(0,1.23fr)_minmax(0,1fr)] 2xl:gap-14">
        <div className="grid min-w-0 items-center gap-6 md:grid-cols-[minmax(0,1.37fr)_minmax(0,1fr)]">
          <div className="min-w-0">
            <p className="section-label mb-7 text-[#805c3b]">Project request</p>
            <h1 className="text-[clamp(2.5rem,9vw,4.5rem)] font-bold leading-[1.1] tracking-[-0.055em] break-words xl:text-[clamp(3rem,4.4vw,4.5rem)]">
              Let’s Talk
              <span className="block text-[0.78em] text-[#976a44]">About Your Idea</span>
            </h1>
            <p className="mt-5 leading-relaxed text-secondary 2xl:text-lg">
              {form?.description || 'Have a project in mind? Tell us what you need, and let’s build a solution together.'}
            </p>
            {form?.prepared_for && (
              <p className="mt-5 inline-flex rounded-full bg-white/70 px-4 py-2 text-sm font-semibold text-[#805c3b]">
                Prepared for {form.prepared_for}
              </p>
            )}
            {form?.expires_at && (
              <p className="mt-4 text-xs text-secondary">
                This link is valid until {new Date(form.expires_at).toLocaleString()}.
              </p>
            )}
          </div>
          <img
            src={building}
            alt=""
            className="h-60 w-full min-w-0 rounded-3xl object-cover object-[65%_42%] md:h-full md:max-h-[630px] md:-translate-y-4"
          />
        </div>

        {loading && (
          <div className="inquiry min-w-0 rounded-3xl bg-[#fcf6ef] p-8 shadow-[0_16px_60px_#42281520]">
            <p className="text-sm text-secondary">Loading form…</p>
          </div>
        )}

        {!loading && unavailable && (
          <div className="inquiry min-w-0 rounded-3xl bg-[#fcf6ef] p-8 shadow-[0_16px_60px_#42281520]">
            <h2 className="text-2xl font-bold tracking-tight">Link unavailable</h2>
            <p className="mt-3 text-sm leading-relaxed text-secondary">
              {unavailable} Please ask your contact at the team for a new link.
            </p>
          </div>
        )}

        {!loading && form && (
          <form
            onSubmit={handleSubmit}
            className="inquiry grid min-w-0 grid-cols-1 gap-x-5 gap-y-6 rounded-3xl bg-[#fcf6ef] p-5 shadow-[0_16px_60px_#42281520] sm:grid-cols-2 sm:p-8 2xl:p-10"
          >
            <div className="col-span-full mb-2">
              <h2 className="text-3xl font-bold tracking-tight 2xl:text-4xl">{form.title || 'Send Us an Email'}</h2>
              <p className="mt-2 text-secondary">Fill in the details below and we’ll get back to you soon.</p>
            </div>
            <label>
              <span>Full Name</span>
              <input
                required
                autoComplete="name"
                placeholder="Your name"
                pattern=".*\S.*"
                value={name}
                onChange={(event) => setName(event.target.value)}
              />
            </label>
            <label>
              <span>Email Address</span>
              <input
                required
                type="email"
                autoComplete="email"
                placeholder="you@example.com"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </label>
            {renderFormQuestions()}
            <div className="col-span-full mt-2 text-center">
              <button className="btn-primary w-full" type="submit" disabled={submitting}>
                {submitting ? 'Submitting…' : <>Submit Project Requirements <ArrowUpRight size={18} /></>}
              </button>
            </div>
          </form>
        )}
        {submitting && <LoadingOverlay message="Submitting your email…" />}
        {!submitting && modal && (
          <SubmitStatusModal
            status={modal.status}
            message={modal.message}
            onClose={() => setModal(null)}
          />
        )}
      </div>
    </main>
  )
}

export default RequestLink
