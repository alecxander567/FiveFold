import logo from '../../assets/fivefold-dark.png'

export default function Logo() {
  return (
    <a href="/#home" aria-label="FiveFold home" className="inline-flex items-center gap-3">
      {/* Display the emblem and lettering side by side from the original PNG. */}
      <svg aria-hidden="true" viewBox="551 48 358 299" className="w-12">
        <image href={logo} width="1417" height="547" />
      </svg>
      <svg aria-hidden="true" viewBox="305 389 807 83" className="w-32">
        <image href={logo} width="1417" height="547" />
      </svg>
    </a>
  )
}
