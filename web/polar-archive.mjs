import {$, el, get, link, select, stamp, svg} from "./shared.mjs";

const palette = {yellow: "#ffdb56", green: "#5cdec0", orange: "#ffa359", red: "#ff5d75"};
let initialized = false;

function map({land, bounds}) {
  const [west, south, east, north] = bounds;
  const x = lon => 4 + 432 * (lon - west)/(east - west);
  const y = lat => 431 - 427 * (lat - south)/(north - south);
  const outline = ring => "M" + ring.map(([lon, lat]) => [x(lon).toFixed(2), y(lat).toFixed(2)].join(",")).join("L") + "Z";
  const root = $("polar-map");
  root.replaceChildren(svg("path", {d: land.map(outline).join(" "), fill: "#bddee3"}));
  for (const lat of [65,70,75,80]) {
    root.append(svg("line", {x1:0,x2:440,y1:y(lat),y2:y(lat),stroke:"#8bb6bc","stroke-dasharray":"2 5"}));
    root.append(svg("text", {x:5, y:y(lat)-5}, lat + "°N"));
  }
  const border = svg("path", {stroke:"#081e35",fill:"none","stroke-width":5,"stroke-linejoin":"round"});
  const area = svg("path", {"fill-opacity":.67,"stroke-width":2.6,"stroke-linejoin":"round"});
  root.append(border, area);
  for (const [name, lon, lat] of [["Tromsø",18.96,69.65],["Bodø",14.40,67.28],["Vardø",31.10,70.37]]) {
    const first = lon < 25;
    root.append(svg("circle", {cx:x(lon),cy:y(lat),r:3.5,stroke:"white",fill:"#082641"}));
    root.append(svg("text", {x:x(lon)+(first?7:-7),y:y(lat)+(first?5:-8),
      "text-anchor":first?"start":"end"},name));
  }
  return record => {
    const d = outline(record.outline);
    border.setAttribute("d",d);
    area.setAttribute("d",d);
    for (const prop of ["fill","stroke"]) area.setAttribute(prop,palette[record.level]);
    root.setAttribute("aria-label","Archived warning area · " + record.area + " · " + stamp(record.published));
  };
}

export async function archiveMap(requested) {
  if (initialized) return;
  initialized = true;
  try {
    const data = await get("./data/polar-archive.json");
    const months = Object.keys(data.months).sort().reverse();
    const start = months.find(m => data.months[m].records.some(r => r.id === requested));
    const draw = map(data);
    const index = $("polar-index");
    select("polar-month", months.map(month => [month, month]), start || months[0]);
    function change(first = false) {
      const month = $("polar-month").value;
      const {records, sources} = data.months[month];
      const last = records.length - 1;
      index.max = String(last);
      $("polar-archive-credit").replaceChildren(
        el("span","MET Norway · Retrieved " + data.retrieved + " · "),
        link("RSS publication times",sources.xml), el("span"," · "),
        link("GeoJSON areas and dates",sources.json), el("span"," · "),
        link("CC BY 4.0","https://creativecommons.org/licenses/by/4.0/"));
      function display(i, initial = false) {
        const record = records[i];
        index.value = String(i);
        $("polar-back").disabled = i === 0;
        $("polar-forward").disabled = i === last;
        $("polar-position").textContent = "Message " + (i+1) + " of " + records.length + " · " + stamp(record.published);
        $("polar-published").textContent = stamp(record.published);
        $("polar-level").textContent = record.type + " · " + record.level;
        $("polar-level").dataset.level = record.level;
        $("polar-label").textContent = record.label;
        $("polar-area").textContent = record.area;
        $("polar-record").textContent = record.id;
        $("polar-interval").textContent = record.interval.map(t => stamp(new Date(t).toISOString())).join(" to ");
        $("polar-cap").href = "https://api.met.no/weatherapi/metalerts/2.0/archive?" +
          new URLSearchParams({cap:record.id,period:month});
        const share = "?view=polar&record=" + encodeURIComponent(record.id) + "#polar-history";
        $("polar-bookmark").href = share;
        if (!initial && !$("polar").hidden) history.replaceState(null,"",share);
        draw(record);
      }
      $("polar-back").onclick = () => display(Number(index.value) - 1);
      $("polar-forward").onclick = () => display(Number(index.value) + 1);
      index.oninput = () => display(Number(index.value));
      display(first && start ? records.findIndex(r => r.id === requested) : 0, first);
    }
    $("polar-month").onchange = () => change();
    change(true);
    $("polar-history-status").textContent = (requested && !start ? "Requested message unavailable. " : "") +
      "Step through each month in publication order. The archive counts messages, including updates.";
    $("polar-history-body").hidden = false;
  } catch {
    initialized = false;
    $("polar-history-status").textContent = "The historical map could not load. Open the MET Norway archive below.";
  }
}
