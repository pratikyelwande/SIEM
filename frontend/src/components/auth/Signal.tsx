// Decorative isometric circuit. All motion finishes after the entrance sequence.
const traces = [
  "M0 0h132l62 35h82l78 45",
  "M-12 16h136l62 35h76l78 45",
  "M-12 48h133l56 31h40l104 59",
  "M-6 100h130l35 20h78l58 33",
  "M80 200l75-43h43l73 42",
  "M-8 228l83-48h18l68-39h29",
  "M0 258l108-61h57l84 47",
  "M55 300l112-64h34l40 23",
];
export default function Signal() {
  return (
    <svg className="signal" viewBox="0 0 720 480" aria-hidden="true">
      <defs>
        <linearGradient id="edge">
          <stop stopColor="#497269" />
          <stop offset=".46" stopColor="#92fbe3" />
          <stop offset=".7" stopColor="#3a8477" />
          <stop offset="1" stopColor="#2b5854" />
        </linearGradient>
        <linearGradient id="surface" x1="0" y1="0" x2=".8" y2="1">
          <stop stopColor="#2a4e4c" />
          <stop offset=".49" stopColor="#172e30" />
          <stop offset="1" stopColor="#0b181c" />
        </linearGradient>
        <linearGradient id="side">
          <stop stopColor="#162e2e" />
          <stop offset=".48" stopColor="#112427" />
          <stop offset=".52" stopColor="#0a1619" />
          <stop offset="1" stopColor="#142528" />
        </linearGradient>
        <pattern id="mesh" width="24" height="14" patternUnits="userSpaceOnUse">
          <path
            d="M0 0L24 14M24 0L0 14"
            stroke="#90c9bc"
            opacity=".12"
            strokeWidth=".65"
          />
        </pattern>
        <path
          id="tile"
          d="M347 84q13-7 26 0l144 82q13 8 0 16l-144 82q-13 7-26 0l-144-82q-13-8 0-16Z"
        />
        <g id="layer">
          <path
            d="M196.5 174v12q0 5 6.5 8l144 82q13 7 26 0l144-82q6.5-3 6.5-8v-12"
            fill="url(#side)"
            stroke="#46716b"
          />
          <use
            href="#tile"
            fill="url(#surface)"
            stroke="url(#edge)"
            strokeWidth="1.6"
          />
          <use href="#tile" fill="url(#mesh)" />
          <path
            d="M242 210l20 11m5 3 4 2m5 3 4 2"
            stroke="#82f7df"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
        </g>
        <g id="tracks" fill="none" stroke="#36504e" strokeWidth="1.1">
          {traces.map((d) => (
            <path key={d} d={d} />
          ))}
          {[
            [132, 0],
            [186, 51],
            [159, 120],
            [121, 48],
            [80, 200],
            [165, 197],
            [167, 236],
            [190, 141],
          ].map(([x, y]) => (
            <circle
              key={x}
              cx={x}
              cy={y}
              r="3.1"
              fill="#19332e"
              stroke="#51887d"
            />
          ))}
          {traces
            .filter((_, i) => i % 3 === 0)
            .map((d, i) => (
              <path
                key={d}
                d={d}
                stroke="#79ecd3"
                strokeWidth="2"
                pathLength="100"
                className="trace"
                style={{ animationDelay: i * 0.36 + "s" }}
              />
            ))}
        </g>
      </defs>
      <use href="#tracks" transform="translate(0 65)" />
      <use href="#tracks" transform="translate(720 65) scale(-1 1)" />
      <g opacity=".58">
        <use
          href="#tile"
          transform="translate(0 162)"
          fill="none"
          stroke="#366358"
          strokeDasharray="5 6"
        />
      </g>
      {[2, 1, 0].map((i) => (
        <g
          key={i}
          transform={"translate(0 " + i * 62 + ")"}
          opacity={1 - i * 0.19}
        >
          <g
            className="float-tile"
            style={{ animationDelay: (2 - i) * 0.14 + "s" }}
          >
            <use href="#layer" />
            {i === 0 && (
              <>
                <use
                  href="#tile"
                  transform="translate(36 17.4) scale(.9)"
                  fill="none"
                  stroke="#79c5b3"
                  opacity=".46"
                />
                <g transform="translate(360 174) matrix(1 .57 -1 .57 0 0)">
                  {[8, 4, 0].map((j) => (
                    <image
                      key={j}
                      href="/siem.svg"
                      x={-52 + j}
                      y={-60 + j}
                      width="104"
                      height="116"
                      opacity={j === 0 ? 1 : 0.26}
                    />
                  ))}
                </g>
              </>
            )}
          </g>
        </g>
      ))}
    </svg>
  );
}
