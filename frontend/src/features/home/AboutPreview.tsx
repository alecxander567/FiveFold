import { ArrowUpRight } from 'lucide-react'

export default function AboutPreview() {
  return (
    <section id="about" className="border-y border-border py-14">
      <div className="container-custom grid gap-6 md:grid-cols-2">
        <div>
          <p className="section-label">About FiveFold</p>
          <h2 className="section-title">Five people, one team.</h2>
        </div>
        <div>
          <p className="max-w-xl text-lg leading-relaxed">
            Based in Davao, Philippines, we design and build websites and mobile
            apps. Our five-person team works together from the first sketch
            through testing and launch.
          </p>
          <a href="/about" className="btn-secondary mt-6">
            More About Us <ArrowUpRight size={17} />
          </a>
        </div>
      </div>
    </section>
  )
}
