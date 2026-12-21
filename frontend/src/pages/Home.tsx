// src/pages/Home.tsx

import Hero from '../features/home/Hero'
import ServicesPreview from '../features/home/ServicesPreview'
import FeaturedProjects from '../features/home/FeaturedProjects'
import TeamPreview from '../features/home/TeamPreview'
import Process from '../features/home/Process'
import CTA from '../features/home/CTA'

function Home() {
  return (
    <main>
      <Hero />
      <ServicesPreview />
      <FeaturedProjects />
      <TeamPreview />
      <Process />
      <CTA />
    </main>
  )
}

export default Home