import {$, el, get, query, select, stamp} from "./shared.mjs";
import {hourKey, dayOf, timeline, compare} from "./polar-model.mjs";
import {archiveMap} from "./polar-archive.mjs";

let started = false;
function example(forecast) {
  $("polar-forecast").setAttribute("aria-pressed", String(forecast));
  $("polar-snow").setAttribute("aria-pressed", String(!forecast));
  $("polar-finnmark").hidden = !forecast;
  $("polar-troms").hidden = forecast;
}
$("polar-forecast").onclick = () => example(true);
$("polar-snow").onclick = () => example(false);

export async function showPolar() {
  const params = query();
  archiveMap(params.get("record"));
  if (started) return;
  started = true;
  const target = params.get("at");
  try {
    const doc = await get("./data/polar.json");
    const model = timeline(doc);
    if (!model.rows.length) {
      $("polar-status").textContent = "No verified check yet. The attempt at " + stamp(doc.last_attempt) +
        " failed. The alert count is unknown. The historical maps below use a separate archive.";
      $("polar-status").classList.add("safety");
      started = false;
      return;
    }
    const stale = Date.now() - Date.parse(doc.checked) > 5 * 3600e3;
    const failed = doc.status !== "ok";
    $("polar-status").textContent = (failed ?
      "Check failed at " + stamp(doc.last_attempt) + ". Showing earlier observations. " :
      stale ? "The newest check is over five hours old. " : "") +
      "Last successful check " + stamp(doc.checked) + ".";
    $("polar-status").classList.toggle("safety", stale || failed);
    explorer(model, target);
    $("polar-ready").hidden = false;
  } catch {
    started = false;
    $("polar-status").textContent = "Could not open the saved list. Try again or explore the earlier cases below.";
  }
}

function explorer({days, rows, byHour, cells, adjacent}, target) {
  let initializing = true;
  const buttons = Array.from({length: 24}, () => el("button"));
  $("polar-grid").replaceChildren(...buttons);
  select("polar-day", days.map(d => [d, d]), days[0]);
  const lastActive = rows.findLastIndex(row => row.sent.length);
  $("polar-active").disabled = lastActive < 0;
  $("polar-active").onclick = () => jump(lastActive);
  $("polar-latest").onclick = () => jump(rows.length - 1);
  $("polar-day").onchange = () => {
    const day = $("polar-day").value;
    const id = rows.findLastIndex(r => dayOf(r.at) === day);
    if (id < 0) draw(day + "T00");
    else jump(id);
  };
  function jump(index) { draw(hourKey(rows[index].at), index); }

  function draw(key, index = byHour(key).at(-1) ?? -1) {
    const day = dayOf(key), hourRows = byHour(key), grid = cells(day);
    $("polar-day").value = day;
    const covered = grid.filter(c => c.ids.length);
    const checks = covered.reduce((sum, c) => sum + c.ids.length, 0);
    $("polar-total").textContent = checks + (checks === 1 ? " check" : " checks") +
      " across " + covered.length + " of 24 hours · " +
      covered.filter(c => c.ids.some(i => rows[i].sent.length)).length + " hours with alerts";
    for (const [i, cell] of grid.entries()) {
      const button = buttons[i];
      button.setAttribute("aria-pressed", String(cell.key === key));
      button.dataset.state = cell.count === null ? "gap" : cell.count ? "alert" : "empty";
      button.setAttribute("aria-label", cell.hour + ":00 UTC, " +
        (cell.count === null ? "no check" : cell.count + " alerts at last check"));
      button.replaceChildren(el("span", cell.hour + "h"), el("strong", cell.count ?? "—"));
      button.onclick = () => draw(cell.key);
    }
    const [prev, next] = adjacent(key, index);
    $("polar-prev").disabled = !rows[prev];
    $("polar-next").disabled = !rows[next];
    $("polar-prev").onclick = () => jump(prev);
    $("polar-next").onclick = () => jump(next);
    $("polar-picker").hidden = hourRows.length < 2;
    select("polar-sample", hourRows.map(i => [String(i), rows[i].at.slice(11,19) + " UTC"]), String(index));
    $("polar-sample").onchange = () => jump(Number($("polar-sample").value));
    const row = rows[index];
    const time = row ? row.at.slice(11,19) : key.slice(11) + ":00–" + key.slice(11) + ":59";
    $("polar-count").textContent = day + " · " + time + " UTC · " +
      (row ? row.sent.length + (row.sent.length === 1 ? " alert" : " alerts") : "No check");
    $("polar-delta").textContent = compare(rows, index);
    $("polar-times").replaceChildren(...(row?.sent || []).map(t =>
      el("li", "Alert issued " + stamp(new Date(t).toISOString()))));
    const url = "?view=polar&at=" + encodeURIComponent(row?.at || key);
    $("polar-link").href = url;
    // A map link must work whichever file loads first.
    const preserve = initializing && (query().has("record") || location.hash);
    if (!$("polar").hidden && !preserve) history.replaceState(null, "", url);
  }
  const exact = rows.findIndex(r => r.at === target);
  if (exact >= 0) jump(exact);
  else if (target && days.includes(dayOf(target)) && /^\d{4}-\d\d-\d\dT([01]\d|2[0-3])$/.test(target))
    draw(target);
  else {
    jump(rows.length - 1);
    if (target) $("polar-status").textContent += " That check is unavailable. Showing the latest one.";
  }
  initializing = false;
}
