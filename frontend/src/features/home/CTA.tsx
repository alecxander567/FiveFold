// src/features/home/CTA.tsx

import { ArrowUpRight } from 'lucide-react'

function CTA() {
  return (
    <section id="contact" className="pb-8">
      <div className="container-custom">
        <div className="relative overflow-hidden rounded-3xl bg-dark px-8 py-12 text-cream md:px-16">
          <div className="pointer-events-none absolute -left-24 -top-40 size-96 rounded-full border-[60px] border-sand/10" />

          <div className="pointer-events-none absolute -bottom-48 -left-10 size-96 rounded-full border-[50px] border-sand/10" />

          <div className="relative z-10 flex flex-col items-start justify-between gap-8 md:flex-row md:items-center lg:pl-48">
            <div>
              <h2 className="text-3xl font-bold tracking-[-0.04em] md:text-4xl">
                Let's work together.
              </h2>

              <p className="mt-3 text-base text-secondary-inverse">
                Have a project in mind? Tell us about it, and let's make it
                happen.
              </p>
            </div>

            <a
              href="mailto:hello@fivefold.dev"
              className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-sand px-7 py-4 text-sm font-bold text-dark transition-all duration-300 hover:-translate-y-1 hover:bg-cream"
            >
              Start a Project
              <ArrowUpRight size={18} />
            </a>
          </div>
        </div>
      </div>
    </section>
  )
}

export default CTA