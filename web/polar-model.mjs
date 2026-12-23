// UTC buckets keep the number and order of archive hours independent of DST.
export const hourKey = s => s.slice(0, 13);
export const dayOf = s => s.slice(0, 10);
export function timeline(doc) {
  const rows = doc.samples;
  const last = rows.at(-1);
  if ((last?.at ?? null) !== doc.checked || (last?.sent.length ?? null) !== doc.count ||
      (doc.status === "ok") !== (Boolean(last) && doc.checked === doc.last_attempt))
    throw new Error("Mismatched polar receipt");
  const hours = new Map();
  for (const [i, row] of rows.entries()) {
    if (!row.at.endsWith("Z") || !Number.isFinite(Date.parse(row.at)) ||
        (i && Date.parse(row.at) <= Date.parse(rows[i - 1].at)) ||
        !Array.isArray(row.sent) || row.sent.some(s => !Number.isFinite(Date.parse(s))))
      throw new Error("Invalid observation");
    const key = hourKey(row.at);
    if (!hours.has(key)) hours.set(key, []);
    hours.get(key).push(i);
  }
  const days = [];
  if (last) {
    const first = Date.parse(dayOf(rows[0].at));
    const end = Date.parse(dayOf(last.at));
    if (end - first > 3650 * 864e5) throw new Error("Implausible history");
    for (let d = end; d >= first; d -= 864e5) days.push(dayOf(new Date(d).toISOString()));
  }
  const byHour = key => hours.get(key) || [];
  const cells = day => Array.from({length: 24}, (_, i) => {
    const hour = String(i).padStart(2, "0");
    const key = day + "T" + hour;
    const ids = byHour(key);
    return {hour, key, ids, count: rows[ids.at(-1)]?.sent.length ?? null};
  });
  const adjacent = (key, index) => {
    if (index >= 0) return [index - 1, index + 1];
    const right = rows.findIndex(row => hourKey(row.at) > key);
    return right < 0 ? [rows.length - 1, -1] : [right - 1, right];
  };
  return {days, cells, byHour, adjacent, rows};
}

export function compare(rows, index) {
  if (index < 0) return "There is no saved observation for this hour. The alert count is unknown.";
  if (!index) return "This is the earliest check in the saved window.";
  const prev = rows[index - 1], row = rows[index];
  const gap = Math.round((Date.parse(row.at) - Date.parse(prev.at)) / 60000);
  const before = prev.sent.length, after = row.sent.length;
  const change = after === before ? "Same count" : after > before ? "Higher count" : "Lower count";
  const age = gap ? gap + (gap === 1 ? " minute" : " minutes") : "less than a minute";
  return change + " compared with " + before + " at the previous check, " + age + " earlier.";
}
