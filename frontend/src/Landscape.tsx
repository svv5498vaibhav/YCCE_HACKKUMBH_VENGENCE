// Deterministic tree line for the landscape on the project page.
function grove(
  count: number,
  start: number,
  end: number,
  base: number,
  scale: number,
  color: string,
) {
  return Array.from({ length: count }, (_, i) => {
    const t = i / count;
    const x = start + (end - start) * t;
    const h = scale * (0.3 + 0.7 * Math.abs(Math.sin(i * 13.382)));
    const y = base - 55 * t + 10 * Math.sin(t * 6);
    return (
      <use
        key={i}
        href="#pine"
        transform={`translate(${x} ${y}) scale(${h / 100})`}
        fill={color}
      />
    );
  });
}

export default function Landscape() {
  return (
    <svg
      aria-hidden="true"
      className="landscape"
      viewBox="0 0 900 240"
      preserveAspectRatio="xMaxYMid slice"
    >
      <defs>
        <linearGradient id="sky" x2=".3" y2="1">
          <stop stopColor="#d0e8e0" />
          <stop offset=".74" stopColor="#fff2d2" />
        </linearGradient>
        <linearGradient id="veil">
          <stop stopColor="#e3f2eb" />
          <stop offset=".25" stopColor="#e3f2eb" stopOpacity=".95" />
          <stop offset=".66" stopColor="#e3f2eb" stopOpacity="0" />
        </linearGradient>
        <path
          id="pine"
          d="M0-100l-4 22 2-1-6 14 4-2-8 16 6-2-10 15 7-2-10 16 8-3-11 15 19-4v16h6v-16l17 4-10-15 8 3-10-16 7 2-10-15 6 2-8-16 4 2-6-14 2 1Z"
        />
        <filter id="grain">
          <feTurbulence
            baseFrequency=".54"
            numOctaves="3"
            stitchTiles="stitch"
          />
        </filter>
      </defs>
      <rect width="900" height="240" fill="url(#sky)" />
      <circle cx="643" cy="94" r="52" fill="#ffcd89" />
      <path
        fill="#fff6df"
        opacity=".8"
        d="M460 76l140-4 30 3-62 3zm160 31 120-6 35 3-90 4z"
      />
      <path
        fill="#accec5"
        d="M120 150 290 83 364 117 457 63 482 76 505 69 585 117 614 112 654 119 730 75 751 84 846 25 900 60V240H120Z"
      />
      <path
        fill="#eff1db"
        d="M411 90l46-27 25 13 23-7 43 26-39-16-18 8-18-3-16-11-16 13 2-6zM765 76l81-51 54 35-56-23-10 13-6-3-33 19 6-9z"
      />
      <path
        fill="#86b6ab"
        d="M200 127l117-42 79 55 96-37 80 33 51-9 39 4 88-29 62-38 88 21v155H200Z"
      />
      <path
        fill="#589589"
        d="M132 116l213 5 119 35 154-10 130-23 152-52v169H132Z"
      />
      <path
        fill="#c2dcd1"
        d="M314 155h388l-220 16 146 8-65 14 93 11-155 36H238Z"
      />
      <path
        fill="#f8edcb"
        d="M600 158l53-2-6 3zm-129 28 89-3-15 3zm25 20 99-3-65 5z"
      />
      <path fill="#38786e" d="M440 240l123-53 120-3 217-66v122z" />
      {grove(100, 532, 919, 202, 42, "#38786e")}
      <path fill="#205950" d="M502 240l107-30 70-9 91-32 130-11v82Z" />
      {grove(50, 758, 940, 219, 100, "#205950")}
      <g fill="#103e38">
        <path d="M550 240l41-12 18-12 34-8 17-14 36-6 20 4 32-1 34 8 68-19 50 9v51z" />
        <use href="#pine" transform="translate(874 212) scale(1.95)" />
        <use href="#pine" transform="translate(818 216) scale(1.24)" />
        <use href="#pine" transform="translate(790 223) scale(.87)" />
        <use href="#pine" transform="translate(610 238) scale(.5)" />
        <g transform="translate(649 92) scale(.95)">
          <path d="M25 31l-13-4-10-8 2-5 13 3 11-3 9 6 13 22q8 5 30 5 20-1 24 11l6-2-5 9-2 10 5 11-1 21h-5l1-19-13-13-3-11-3 13-8 10-2 18h-5l2-22 8-15q-11 5-29-1l-1 37h-5l-1-32-10 31h-5l9-40-8-11z" />
          <path d="M30 21q4-12 17-12-5 10-17 12M22 18Q12 15 12 7q10 2 10 11" />
          <path
            fill="none"
            stroke="#103e38"
            strokeWidth="2.6"
            strokeLinecap="round"
            d="M28 18Q20 9 24-1T18-24M23 4Q9 4 6-12M22-11Q13-11 11-22M29 16Q33 3 41-1T52-19M33 7Q32-8 39-17M46-4L57-7M36-11L34-22"
          />
        </g>
      </g>
      <path
        stroke="#275952"
        strokeWidth="1.8"
        fill="none"
        d="M535 46q7-2 12 4 4-7 11-7m-46 14q6-1 9 3 4-5 8-5m41-23q4 0 7 3 3-5 8-6"
      />
      <rect width="900" height="240" filter="url(#grain)" opacity=".095" />
      <rect width="900" height="240" fill="url(#veil)" />
    </svg>
  );
}
