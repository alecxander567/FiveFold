// src/features/home/TeamPreview.tsx

import { ArrowUpRight, UserRound } from 'lucide-react'

const members = [
  { name: 'Earl Lawrence Obguia', image: '/images/team/earl.png' },
  { name: 'Aaron Jalapon Arquillano', image: '/images/team/aaron.png' },
  { name: 'Alec Xander Espaldon', image: '/images/team/alec.png', zoom: true },
  { name: 'Edrian Rosales', image: '/images/team/edrian.png' },
  { name: 'Ivan Kert Mercadal', image: null },
]

function TeamPreview() {
  return (
    <section id="team" className="bg-cream py-16">
      <div className="container-custom">
        <div className="grid items-center gap-10 lg:grid-cols-[1fr_2.3fr]">
          <div>
            <p className="section-label">Meet FiveFold</p>

            <h2 className="section-title">
              The Team
              <br />
              Behind the Work
            </h2>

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
              <article key={member.name} className="group min-w-0">
                <div className="flex aspect-[3/4.3] items-center justify-center overflow-hidden rounded-2xl bg-[#d4c8ba]">
                  {member.image ? (
                    <img
                      src={member.image}
                      alt=""
                      loading="lazy"
                      className={`h-full w-full object-cover transition-transform duration-500 ${
                        member.zoom
                          ? 'origin-[50%_18%] scale-[2.2] group-hover:scale-[2.3]'
                          : 'group-hover:scale-105'
                      }`}
                    />
                  ) : (
                    <UserRound aria-hidden="true" size={80} strokeWidth={1} className="text-dark/30" />
                  )}
                </div>
                <h3 className="mt-3 text-center text-sm font-bold text-balance">
                  {member.name}
                </h3>
              </article>
            ))}
          </div>
        </div>
      </div>
    </section>
  )
}

export default TeamPreview