/** Red-pencil marks, drawn by hand in the certificate's own pixels (1600 by 1130). */
const MARKS = {
  company: 'M300 160C236 170 232 214 292 224c150 12 700 14 940 5 90-4 128-14 124-38-5-30-120-40-420-41-300 0-560 0-668 14',
  tick: 'M1384 196l17 21c12-26 26-44 52-62',
  holder: 'M322 508c-14-24 60-37 124-36 76 1 118 13 112 33-7 22-78 27-134 25-60-2-108-9-106-28 1-14 36-25 82-31',
  shares: 'M292 612c-5-20 18-32 40-31 25 2 34 17 29 34-6 17-30 24-49 19-17-5-24-17-18-31',
  serials: 'M578 634c70-7 180 3 274-4M583 641c60-3 130 1 190-2',
}
export function Pencil({ marks }: { marks: (keyof typeof MARKS)[] }) {
  return (
    <svg className="pencil" viewBox="0 0 1600 1130" aria-hidden="true">
      {marks.map((m, i) => <path key={m} d={MARKS[m]} pathLength="1" style={{ animationDelay: `${0.3 + i * 0.45}s` }} />)}
    </svg>
  )
}
