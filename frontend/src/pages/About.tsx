import TeamPreview from '../features/home/TeamPreview'
import Process from '../features/home/Process'
import CTA from '../features/home/CTA'

export default function About() {
  return (
    <main>
      <title>About FiveFold</title>
      <section className="bg-dark py-16 text-cream md:py-24">
        <div className="container-custom">
          <p className="section-label text-sand">About FiveFold</p>
          <h1 className="max-w-4xl text-5xl font-extrabold tracking-[-0.06em] md:text-7xl">
            A software team based in Davao, Philippines.
          </h1>
          <div className="mt-8 grid max-w-5xl gap-6 text-lg leading-relaxed md:grid-cols-2">
            <p>
              We start with the people who will use your product. What do they
              need to get done? Where do they get stuck? Their answers guide
              the screens we design and the features we build.
            </p>
            <p>
              Our team of five brings interface design, web and iOS development,
              and quality assurance together. We build the services behind each
              screen, test the finished product, and document how it works.
            </p>
          </div>
        </div>
      </section>
      <TeamPreview />
      <Process />
      <CTA />
    </main>
  )
}
