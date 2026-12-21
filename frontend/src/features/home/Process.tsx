// src/features/home/Process.tsx

import {
  Lightbulb,
  Pencil,
  CodeXml,
  Rocket,
  ArrowRight,
} from 'lucide-react'

const steps = [
  {
    icon: Lightbulb,
    title: 'Discover',
    description: 'Understand your goals and requirements.',
  },
  {
    icon: Pencil,
    title: 'Design',
    description: 'Turn ideas into meaningful designs.',
  },
  {
    icon: CodeXml,
    title: 'Develop',
    description: 'Build, test, and refine the solution.',
  },
  {
    icon: Rocket,
    title: 'Deliver',
    description: 'Launch and support your success.',
  },
]

function Process() {
  return (
    <section id="process" className="border-t border-border py-14">
      <div className="container-custom">
        <div className="grid gap-12 lg:grid-cols-[1fr_3fr]">
          <div>
            <p className="section-label">Our Process</p>

            <h2 className="section-title">
              From idea
              <br />
              to impact.
            </h2>
          </div>

          <div className="grid grid-cols-2 gap-8 md:grid-cols-4">
            {steps.map((step, index) => {
              const Icon = step.icon

              return (
                <div key={step.title} className="relative">
                  <div className="mb-4 flex size-14 items-center justify-center rounded-xl border border-dark/15">
                    <Icon size={30} strokeWidth={1.5} />
                  </div>

                  <h3 className="text-xl font-bold tracking-tight">
                    {step.title}
                  </h3>

                  <p className="mt-2 max-w-[165px] text-sm leading-relaxed">
                    {step.description}
                  </p>

                  {index < steps.length - 1 && (
                    <ArrowRight
                      size={20}
                      strokeWidth={1.5}
                      className="absolute right-3 top-5 hidden md:block"
                    />
                  )}
                </div>
              )
            })}
          </div>
        </div>
      </div>
    </section>
  )
}

export default Process