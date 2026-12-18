// Decorative vector drawing, independent of case data.
export function Helix() {
  const points = Array.from({ length: 141 }, (_, i) => {
    const x = i * 4
    const y = Math.sin(i * Math.PI / 42) * 74
    return { x, a: 180 - y, b: 180 + y }
  })
  return <svg aria-hidden="true" viewBox="0 0 560 360" fill="none"
    className="absolute top-1/2 -right-8 hidden w-[46%] -translate-y-1/2 md:block">
    <defs>
      <pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse">
        <circle cx="2" cy="2" r="1.1" fill="#58aba6" opacity=".5" />
      </pattern>
    </defs>
    <rect width="560" height="360" fill="url(#grid)" />
    <g transform="rotate(-24 280 180)">
      {points.map(({x,a,b},i) => i % 3 === 0 &&
        <line key={x} x1={x} x2={x} y1={a} y2={b} stroke="#48b4a7" opacity=".65" strokeWidth="2" />)}
      {(['a','b'] as const).map((side,index) => <g key={side} stroke={index ? '#087b78' : '#204969'}>
        <polyline points={points.map(p => [p.x, p[side]].join(',')).join(' ')} strokeWidth="3" />
        {points.map((p,i) => i % 3 === 0 &&
          <circle key={i} cx={p.x} cy={p[side]} r="4" fill="#f5fdfd" strokeWidth="2.5" />)}
      </g>)}
    </g>
  </svg>
}
