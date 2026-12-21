// src/features/home/Hero.tsx

import { ArrowUpRight } from 'lucide-react'

const stats = [
  { value: '5', label: 'Team Members' },
  { value: '10+', label: 'Projects' },
  { value: '3+', label: 'Years of Experience' },
]

function Hero() {
  return (
    <section
      id="home"
      className="relative overflow-hidden bg-[radial-gradient(ellipse_at_85%_45%,#e1d3c3_0%,#f5efe7_65%)]"
    >
      <div className="container-custom relative z-10 py-16 md:py-20 lg:py-24">
        <div className="max-w-3xl">
          <p className="section-label">
            Software Development Team · Davao, PH
          </p>

          <h1 className="mt-6 text-[clamp(3rem,6.5vw,6rem)] font-extrabold leading-[0.98] tracking-[-0.065em]">
            Your vision.
            <br />
            <span className="text-gold">Our innovation.</span>
          </h1>

          <p className="mt-7 max-w-[470px] text-base leading-relaxed md:text-xl">
            We design, develop, and deliver digital solutions that turn ideas
            into real, meaningful impact.
          </p>

          <div className="mt-8 flex flex-wrap gap-4">
            <a href="#contact" className="btn-primary">
              Let's Talk
              <ArrowUpRight size={18} />
            </a>

            <a href="#projects" className="btn-secondary">
              Explore Our Work
            </a>
          </div>

          <div className="mt-12 flex divide-x divide-dark/20">
            {stats.map((stat) => (
              <div
                key={stat.label}
                className="px-4 first:pl-0 last:pr-0 md:px-10"
              >
                <h3 className="text-3xl font-bold tracking-tight md:text-4xl">
                  {stat.value}
                </h3>

                <p className="mt-1 text-xs md:text-sm">
                  {stat.label}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}

export default Hero