// A metric with no data behind it is null. Show a dash for it, never a made-up number.
export const pct = (v: number | null | undefined): string => (v == null ? '—' : `${v}%`);

// The 2D pages say "SIMULATION" when the server runs a simulator, so the 3D view must too:
// "LIVE" would suggest a real fleet.
export const dataMode = (simEnabled: boolean | undefined): string => (simEnabled ? 'SIMULATION' : 'LIVE');
