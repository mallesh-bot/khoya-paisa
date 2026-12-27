const PATHS = {
  check: 'M4 12.5l5 5L20 6.5', alert: 'M12 3.5L22 20.5H2L12 3.5zM12 10v5M12 17.6v.4', stop: 'M8.5 3h7L21 8.5v7L15.5 21h-7L3 15.5v-7L8.5 3zM8.5 8.5l7 7M15.5 8.5l-7 7',
  info: 'M12 21a9 9 0 100-18 9 9 0 000 18zM12 11v5.5M12 7.6v.4', sound: 'M4 9.5v5h3.5L12 18.5v-13L7.5 9.5H4zM15.5 9a4.5 4.5 0 010 6M18 6.5a8 8 0 010 11',
  play: 'M8 5.5v13l11-6.5L8 5.5z', mic: 'M12 3.5a3 3 0 013 3v5a3 3 0 01-6 0v-5a3 3 0 013-3zM5.5 11.5a6.5 6.5 0 0013 0M12 18v3', square: 'M7 7h10v10H7z', camera: 'M4 8h3.5L9 5.5h6L16.5 8H20v11H4V8zM12 16.5a3.3 3.3 0 100-6.6 3.3 3.3 0 000 6.6z',
  down: 'M12 4v11M7 10.5l5 5 5-5M5 20h14', arrow: 'M5 12h14M13 6l6 6-6 6', plus: 'M12 5v14M5 12h14',
}
export type IconName = keyof typeof PATHS
export const Icon = ({ name, size = 22 }: { name: IconName; size?: number }) => (
  <svg className="icon" viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={PATHS[name]} /></svg>
)
