// src/features/home/FeaturedProjects.tsx

import {
  ArrowUpRight,
  Dumbbell,
  CalendarDays,
  ShieldCheck,
} from 'lucide-react'

const projects = [
  {
    title: 'Gym Management System',
    category: 'Web App',
    description:
      'Membership, attendance, and payment management for fitness gyms.',
    icon: Dumbbell,
    background: 'from-[#d8cfc0] to-[#948879]',
  },
  {
    title: 'Pickleball Booking System',
    category: 'Web App',
    description: 'Online court reservation and scheduling platform.',
    icon: CalendarDays,
    background: 'from-[#53756a] to-[#1c3530]',
  },
  {
    title: 'Phishing URL Detection',
    category: 'AI / Machine Learning',
    description:
      'AI-powered system for detecting malicious and phishing URLs.',
    icon: ShieldCheck,
    background: 'from-[#283344] to-[#10151d]',
  },
]

function FeaturedProjects() {
  return (
    <section id="projects" className="bg-dark py-16 text-cream">
      <div className="container-custom">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-5">
          <div>
            <p className="section-label">Featured Work</p>
            <h2 className="section-title">Selected Projects</h2>
          </div>

          <a
            href="#project-list"
            className="flex items-center gap-2 text-sm font-semibold underline underline-offset-4 hover:text-sand"
          >
            View All Projects
            <ArrowUpRight size={17} />
          </a>
        </div>

        <div
          id="project-list"
          className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3"
        >
          {projects.map((project) => {
            const Icon = project.icon

            return (
              <article
                key={project.title}
                className="group rounded-2xl border border-sand/70 bg-white/[0.03] p-4 transition-all duration-300 hover:-translate-y-1 hover:border-sand"
              >
                <div
                  className={`relative flex aspect-[2/1] items-center justify-center overflow-hidden rounded-xl bg-linear-to-br ${project.background}`}
                >
                  <Icon
                    size={64}
                    strokeWidth={1.3}
                    className="text-secondary-inverse transition-transform duration-500 group-hover:scale-110"
                  />

                  <span className="absolute bottom-3 left-3 rounded-lg bg-sand px-3 py-1 text-xs font-bold text-dark">
                    {project.category}
                  </span>
                </div>

                <div className="flex items-center justify-between gap-4 px-1 pb-2 pt-6">
                  <div>
                    <h3 className="text-xl font-bold tracking-tight">
                      {project.title}
                    </h3>

                    <p className="mt-2 text-sm leading-relaxed text-secondary-inverse">
                      {project.description}
                    </p>
                  </div>

                  <a
                    href={`mailto:fivefoldsoftwaredevelopment@gmail.com?subject=${encodeURIComponent(project.title)}`}
                    aria-label={`Ask about ${project.title}`}
                    className="flex size-11 shrink-0 items-center justify-center rounded-full bg-cream/20 transition-colors hover:bg-sand hover:text-dark"
                  >
                    <ArrowUpRight size={22} />
                  </a>
                </div>
              </article>
            )
          })}
        </div>
      </div>
    </section>
  )
}

export default FeaturedProjects