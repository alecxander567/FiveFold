// src/features/home/Hero.tsx

import { ArrowUpRight } from 'lucide-react'
import cafeHero from '../../assets/cafe-hero.png'
import './Hero.css'

const stats = [
  { value: '5', label: 'Team Members' },
  { value: '10+', label: 'Projects' },
  { value: '3+', label: 'Years of Experience' },
]

function Hero() {
  return (
    <section
      id="home"
      className="hero relative isolate overflow-hidden"
    >
      <img src={cafeHero} alt="" fetchPriority="high" className="hero-photo" />
      <div className="container-custom relative pt-28 pb-4 lg:pt-8 lg:pb-40">
        <div className="max-w-3xl">
          <p className="section-label">
            Software Development Team · Davao, PH
          </p>

          <h1 className="mt-6 text-[min(11vw,5rem)] font-extrabold leading-[0.98] tracking-[-0.065em] lg:text-[min(6.25vw,6rem)]">
            Your vision.
            <br />
            <span className="text-gold">Our innovation.</span>
          </h1>

          <p className="mt-7 max-w-[min(37vw,470px)] text-base leading-relaxed max-lg:max-w-md md:text-xl">
            We design, develop, and deliver digital solutions that turn ideas
            into real, meaningful impact.
          </p>

          <div className="mt-8 flex flex-wrap gap-3 max-sm:[&>a]:px-3">
            <a href="/contact" className="btn-primary">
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
                className="px-3 first:pl-0 last:pr-0 md:px-6 xl:px-10"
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
