// src/features/home/ServicesPreview.tsx

import {
  Monitor,
  Layers,
  Smartphone,
  CodeXml,
  PenTool,
  Headset,
  ArrowUpRight,
} from 'lucide-react'

const services = [
  {
    icon: Monitor,
    title: 'Website Development',
    description: 'Modern, responsive, and business-ready websites.',
  },
  {
    icon: Layers,
    title: 'Web Application',
    description: 'Scalable and secure web-based systems.',
  },
  {
    icon: Smartphone,
    title: 'Mobile Application',
    description: 'User-centered mobile apps for Android and iOS.',
  },
  {
    icon: CodeXml,
    title: 'Custom Software',
    description: 'Tailored solutions for your unique needs.',
  },
  {
    icon: PenTool,
    title: 'UI/UX Design',
    description: 'Intuitive and engaging digital experiences.',
  },
  {
    icon: Headset,
    title: 'Maintenance & Support',
    description: 'Reliable updates, monitoring, and support.',
  },
]

function ServicesPreview() {
  return (
    <section id="services" className="bg-light py-14">
      <div className="container-custom">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-5">
          <div>
            <p className="section-label">What We Do</p>
            <h2 className="section-title">Our Services</h2>
          </div>

          <a
            href="#services-list"
            className="flex items-center gap-2 text-sm font-bold transition-colors hover:text-gold"
          >
            View All Services
            <ArrowUpRight size={17} />
          </a>
        </div>

        <div
          id="services-list"
          className="grid grid-cols-1 gap-4 sm:grid-cols-2 md:grid-cols-3 xl:grid-cols-6"
        >
          {services.map((service) => {
            const Icon = service.icon

            return (
              <article
                key={service.title}
                className="group rounded-2xl border border-border p-6 transition-all duration-300 hover:-translate-y-1 hover:border-gold hover:bg-white hover:shadow-lg"
              >
                <Icon
                  size={34}
                  strokeWidth={1.7}
                  className="mb-5 transition-colors group-hover:text-gold"
                />

                <h3 className="mb-3 max-w-[140px] text-xl font-bold leading-tight tracking-tight">
                  {service.title}
                </h3>

                <p className="text-sm leading-relaxed text-secondary">
                  {service.description}
                </p>
              </article>
            )
          })}
        </div>
      </div>
    </section>
  )
}

export default ServicesPreview