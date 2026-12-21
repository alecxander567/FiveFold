// src/features/home/TeamPreview.tsx

import { ArrowUpRight, UserRound } from 'lucide-react'

const members = [
  {
    role: 'Project Lead',
    specialization: 'UI/UX & Frontend',
    image: '/images/team/member-1.jpg',
  },
  {
    role: 'Backend',
    specialization: 'Developer',
    image: '/images/team/member-2.jpg',
  },
  {
    role: 'iOS',
    specialization: 'Developer',
    image: '/images/team/member-3.jpg',
  },
  {
    role: 'QA &',
    specialization: 'Documentation',
    image: '/images/team/member-4.jpg',
  },
  {
    role: 'Developer',
    specialization: 'Intern',
    image: '/images/team/member-5.jpg',
  },
]

function TeamPreview() {
  return (
    <section id="team" className="bg-cream py-16">
      <div className="container-custom">
        <div className="grid items-center gap-10 lg:grid-cols-[1fr_2.3fr]">
          <div id="about">
            <p className="section-label">Meet FiveFold</p>

            <h2 className="section-title">
              The Team
              <br />
              Behind the Work
            </h2>

            <p className="mt-5 max-w-sm text-base leading-relaxed">
              A group of developers, designers, and problem-solvers passionate
              about building impactful digital solutions.
            </p>

            <a href="#team-members" className="btn-primary mt-6">
              Meet Our Team
              <ArrowUpRight size={17} />
            </a>
          </div>

          <div
            id="team-members"
            className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5"
          >
            {members.map((member) => (
              <article
                key={member.image}
                className="group relative aspect-[3/4.3] overflow-hidden rounded-2xl bg-[#d4c8ba]"
              >
                <div className="absolute inset-0 flex items-center justify-center">
                  <UserRound
                    size={90}
                    strokeWidth={1}
                    className="text-dark/30"
                  />
                </div>

                {/* Add member photos inside frontend/public/images/team/ */}
                <img
                  src={member.image}
                  alt={`${member.role} ${member.specialization}`}
                  loading="lazy"
                  onError={(event) => {
                    event.currentTarget.style.display = 'none'
                  }}
                  className="absolute inset-0 h-full w-full object-cover grayscale transition-transform duration-500 group-hover:scale-105"
                />

                <div className="absolute inset-0 bg-linear-to-t from-black/85 via-black/10 to-transparent" />

                <div className="absolute bottom-0 left-0 p-4 text-white">
                  <h3 className="text-sm font-bold">
                    {member.role}
                  </h3>

                  <p className="mt-1 text-xs font-medium">
                    {member.specialization}
                  </p>
                </div>
              </article>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}

export default TeamPreview