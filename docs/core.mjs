export function classify(updated, now, minutes) {
  if (!Number.isInteger(minutes) || minutes < 1 || minutes > 525600) return {state:"invalid", expires:null};
  if (!Number.isFinite(updated)) return {state:"unavailable", expires:null};
  if (updated > now) return {state:"future", expires:null};
  const expires = updated + minutes * 60000;
  return {state: now > expires ? "stale" : "fresh", expires};
}
