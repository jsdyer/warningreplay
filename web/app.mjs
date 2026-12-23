import {
  $,
  el,
  link,
  get,
  select,
  query,
  state,
  fail,
  status,
  stamp,
  fold,
  svg,
  fmt,
} from "./shared.mjs";
import { showUK, stopUK } from "./uk.mjs";
import { showPolar } from "./polar.mjs";
import { frames } from "./model.mjs";
const offices = {
  CWVR: "Pacific",
  CWHX: "Atlantic",
  CWTO: "Ontario",
  CWUL: "Quebec",
  CWNT: "North",
  CWWG: "Prairies",
};
const day = (d) => d.slice(0, 4) + "-" + d.slice(4, 6) + "-" + d.slice(6);
const colour = (x) =>
  x.info.status !== "active" || x.msg.type === "Cancel"
    ? "#93a1a9"
    : { yellow: "#ffda49", orange: "#ff8e34", red: "#e54840" }[
        x.info.colour.toLowerCase()
      ] || "#a28cdd";
async function load(file) {
  const r = await fetch("./data/" + file);
  if (!r.ok) throw Error("Missing bulletin file");
  const b = await r.arrayBuffer();
  return new Uint8Array(b)[0] === 31
    ? new Response(
        new Blob([b]).stream().pipeThrough(new DecompressionStream("gzip")),
      ).json()
    : JSON.parse(new TextDecoder().decode(b));
}
async function start() {
  const [s, land] = await Promise.all(
    ["status", "map"].map((k) => get("./data/" + k + ".json")),
  );
  status(s);
  const p = query(),
    days = Object.keys(s.days).sort().reverse(),
    cache = new Map();
  let groups = {},
    seq = [],
    areas = {},
    files = [],
    idx = 0,
    chosen = "",
    fr = p.get("lang") === "fr",
    timer = null,
    serial = 0,
    project,
    path;
  select(
    "day",
    days.map((d) => [d, day(d)]),
    p.get("day"),
  );
  function stop() {
    clearTimeout(timer);
    timer = null;
    $("play").textContent = "Play replay";
  }
  $("canada").addEventListener("leave",stop);
  function options(want, place, at) {
    stop();
    groups = {};
    for (const d of days.filter(
      (d) =>
        d <= $("day").value &&
        Date.parse(day($("day").value)) - Date.parse(day(d)) < 7 * 86400000,
    )) {
      for (const [o, r] of Object.entries(s.days[d]))
        for (const [e, v] of Object.entries(r.events)) {
          const k = o + "|" + e,
            g = (groups[k] ??= { o, e, places: new Set(), count: 0 });
          v.places.forEach((t) => g.places.add(t));
          g.count += v.count;
        }
    }
    const q = fold($("q").value.trim());
    const entries = Object.entries(groups)
      .filter(([k, g]) =>
        fold([k, offices[g.o], ...g.places].join(" ")).includes(q),
      )
      .sort(([a], [b]) => a.localeCompare(b));
    select(
      "group",
      entries.map(([k, g]) => [
        k,
        (offices[g.o] || g.o) + " · " + g.e + " (" + g.count + ")",
      ]),
      want,
    );
    places(place, at, q);
  }
  function places(place, at, q = "") {
    const names = [...(groups[$("group").value]?.places || [])].sort();
    const hits = q ? names.filter((x) => fold(x).includes(q)) : [];
    select(
      "place",
      [["", "All areas"], ...names.map((n) => [n, n])],
      place || hits[0],
    );
    build(at).catch(fail);
  }
  async function build(at) {
    const ticket = ++serial;
    stop();
    seq = [];
    chosen = "";
    const g = groups[$("group").value];
    for (const id of [
      "body",
      "previous",
      "map",
      "headline",
      "summary",
      "issued",
      "source",
      "tick",
      "totals",
      "files",
      "area",
    ])
      $(id).replaceChildren();
    for (const id of ["play", "prev", "next", "step", "lang"])
      $(id).disabled = true;
    $("share").removeAttribute("href");
    $("coverage").textContent = g
      ? "Opening the saved bulletins…"
      : "No match in these seven days. Try another end date or a shorter search.";
    if (!g) return;
    files = days
      .filter(
        (d) =>
          d <= $("day").value &&
          Date.parse(day($("day").value)) - Date.parse(day(d)) < 7 * 86400000,
      )
      .map((d) => s.days[d][g.o]?.file)
      .filter(Boolean);
    const chunks = await Promise.all(
      files.map((f) => {
        if (!cache.has(f)) cache.set(f, load(f));
        return cache.get(f);
      }),
    );
    if (ticket !== serial) return;
    areas = Object.assign({}, ...chunks.map((x) => x.areas));
    seq = frames(
      chunks.flatMap((x) => x.messages),
      areas,
      g.e,
      $("place").value,
    );
    if (!seq.length) {
      $("coverage").textContent = "No recorded steps for that selection.";
      return;
    }
    $("coverage").textContent =
      seq.length +
      " steps · " +
      g.o +
      " · " +
      day(files.at(-1).slice(0, 8)) +
      " to " +
      day(files[0].slice(0, 8)) +
      " · " +
      fmt(s.count) +
      " bulletins across the archive since " +
      day(days.at(-1));
    idx = Math.max(
      0,
      seq.findIndex((x) => x.msg.id === at),
    );
    $("step").max = seq.length - 1;
    $("step").disabled = false;
    $("play").disabled = seq.length < 2;
    const zones = new Set(seq.flatMap((f) => f.shown.map((x) => x.area)));
    project = projectMap([...zones].flatMap((a) => a.rings));
    path = (rings) =>
      rings
        .map(
          (r) =>
            "M" +
            r
              .map((pt) =>
                project(pt)
                  .map((v) => v.toFixed(1))
                  .join(","),
              )
              .join("L") +
            "Z",
        )
        .join("");
    const base = svg("g");
    for (const x of land) {
      const n = svg("path", {
        d: path(x.rings),
        fill: x.canada ? "#fbf7e9" : "#dce3db",
        stroke: "#798c95",
        "stroke-width": 0.65,
      });
      n.append(svg("title", {}, x.name));
      base.append(n);
    }
    $("map").append(base, svg("g", { id: "zones" }));
    render(p.get("area"));
  }
  function translation(x) {
    if (!fr || x.msg.type === "Cancel") return x.info;
    return (
      x.msg.info.find(
        (i) =>
          i.lang === "fr" &&
          i.code === x.info.code &&
          i.status === x.info.status &&
          i.areas.some((a) => areas[a].clc && areas[a].clc === x.area.clc),
      ) || x.info
    );
  }
  function wording(id, x) {
    const box = $(id);
    box.replaceChildren();
    if (!x) {
      box.append(
        el("p", "No earlier wording for this area in the selected window."),
      );
      return;
    }
    const i = translation(x);
    box.append(
      el("h3", i.headline || i.event),
      el(
        "p",
        stamp(x.msg.sent) + " · " + i.lang.toUpperCase() + " · " + i.status,
        "fine",
      ),
      el("p", i.description || "No description supplied."),
      el("p", i.instruction),
      link("Original CAP message ↗", x.msg.url),
    );
  }
  function render(want = "") {
    const f = seq[idx];
    if (!f) return;
    const preferred =
      f.changed.find((x) => x.area.name === $("place").value) ||
      f.changed.at(-1);
    const rows = [...f.shown].sort((a, b) =>
      a.area.name.localeCompare(b.area.name),
    );
    const x = rows.find((x) => x.key === want) || preferred;
    chosen = x.key;
    select(
      "area",
      rows.map((y) => [
        y.key,
        y.area.name +
          " · " +
          y.info.status +
          (y.msg === f.msg ? " · this step" : " · carried"),
      ]),
      chosen,
    );
    $("step").value = idx;
    $("tick").textContent =
      "Step " +
      (idx + 1) +
      " of " +
      seq.length +
      " · " +
      stamp(f.msg.sent) +
      " · " +
      f.msg.type;
    $("prev").disabled = !idx;
    $("next").disabled = idx === seq.length - 1;
    const zones = $("zones");
    zones.replaceChildren();
    for (const y of [...rows.filter((y) => y !== x), x]) {
      const n = svg("path", {
        d: path(y.area.rings),
        class: "zone",
        fill: colour(y),
        "fill-opacity": 0.83,
        stroke: y === x ? "#101924" : "#5d5862",
        "stroke-width": y === x ? 3 : 1,
      });
      n.append(svg("title", {}, y.area.name + " · " + y.info.headline));
      n.onclick = () => {
        stop();
        render(y.key);
      };
      zones.append(n);
    }
    const t = svg(
      "text",
      {
        x: 15,
        y: 28,
        fill: "#12283f",
        stroke: "white",
        "stroke-width": 4,
        "paint-order": "stroke",
        "font-size": 18,
        "font-weight": 700,
      },
      stamp(f.msg.sent),
    );
    zones.append(t);
    const label = x.area.name;
    const bounds = [...x.area.rings].sort((a,b)=>b.length-a.length)[0]?.map(project) || [];
    if (bounds.length) {
      const mid = i => (Math.min(...bounds.map(p=>p[i]))+Math.max(...bounds.map(p=>p[i])))/2;
      const mark = svg("text", {x:Math.max(143, Math.min(497,mid(0))), y:Math.max(52,Math.min(413,mid(1))),
        "text-anchor":"middle", fill:"#10243b", stroke:"#fff", "stroke-width":5,
        "paint-order":"stroke","pointer-events":"none","font-size":16,"font-weight":700},
        label.length>32 ? label.slice(0,30)+"…" : label);
      zones.append(mark);
    }
    $("totals").textContent =
      f.active +
      " active area notices in this reconstruction · " +
      f.changed.length +
      " touched by this message";
    $("issued").textContent =
      (x.msg === f.msg ? "This step" : "Carried from earlier") +
      " · " +
      stamp(x.msg.sent);
    $("headline").textContent = translation(x).headline || x.info.event;
    $("summary").textContent =
      x.area.name +
      " · " +
      x.info.status +
      " · " +
      x.info.severity +
      (x.info.expires ? " · Listed expiry " + stamp(x.info.expires) : "") +
      (x.previous
        ? " · " +
          (x.info.description === x.previous.info.description
            ? "Description unchanged"
            : "Description changed")
        : " · First appearance in this window");
    $("lang").disabled = false;
    $("lang").textContent = fr ? "English" : "Français";
    $("source").replaceChildren(
      link("Current official alerts ↗", "https://weather.gc.ca/"),
      " · ",
      link("Original XML", x.msg.url),
    );
    wording("body", x);
    wording("previous", x.previous);
    $("files").replaceChildren(
      el("p", "Selected message · " + x.msg.id),
      el("p", "Original SHA-256 · " + x.msg.sha256),
      el(
        "p",
        "CAP references · " + (x.msg.refs.join(" · ") || "None supplied"),
      ),
      ...files.map((f) => link(f + " · compressed JSON", "./data/" + f)),
    );
    state({
      day: $("day").value,
      group: $("group").value,
      place: $("place").value,
      at: f.msg.id,
      area: chosen,
      lang: fr ? "fr" : "",
    });
  }
  function advance() {
    if (idx >= seq.length - 1) {
      stop();
      return;
    }
    timer = setTimeout(
      () => {
        idx++;
        render();
        advance();
      },
      Number($("speed").value),
    );
  }
  $("play").onclick = () => {
    if (timer) {
      stop();
      return;
    }
    if (idx === seq.length - 1) {
      idx = 0;
      render();
    }
    $("play").textContent = "Pause";
    advance();
  };
  $("prev").onclick = () => {
    stop();
    idx--;
    render();
  };
  $("next").onclick = () => {
    stop();
    idx++;
    render();
  };
  $("step").oninput = () => {
    stop();
    idx = +$("step").value;
    render();
  };
  $("area").onchange = () => {
    stop();
    render($("area").value);
  };
  $("lang").onclick = () => {
    fr = !fr;
    render(chosen);
  };
  $("day").onchange = () => options($("group").value);
  $("q").oninput = () => options($("group").value);
  $("group").onchange = () => places("", "", fold($("q").value));
  $("place").onchange = () => build().catch(fail);
  const missing = [...new Set([...(s.retry||[]), ...(s.unresolved_days||[])])];
  $("gaps").textContent = "Saved issues from "+day(days.at(-1))+" to "+day(days[0])+
    ". Coverage can be partial."+(missing.length ? " Incomplete dates · "+missing.map(day).join(", ") : "");
  const archive = days.flatMap(d=>Object.entries(s.days[d]).flatMap(([o,r])=>
    Object.entries(r.events).map(([event,v])=>({d,o,event,...v}))));
  let limit=8;
  function search(){
    const q=fold($("history").value).trim().split(/\s+/).filter(Boolean);
    const found=[];
    for(const item of archive){
      const prefix=fold([offices[item.o],item.o,item.event,day(item.d)].join(" "));
      const local=q.filter(w=>!prefix.includes(w));
      const place=local.length ? item.places.find(n=>local.every(w=>fold(n).includes(w))) : "";
      if(local.length && !place)continue;
      found.push({...item,place});
    }
    if(!q.length)found.sort((a,b)=>b.count-a.count);
    $("hits").textContent=found.length ? fmt(found.length)+" matches · "+(q.length?"newest first":"busiest dates first") : "No matching dates. Try a shorter place or hazard.";
    $("matches").replaceChildren();
    for(const item of found.slice(0,limit)){
      const group=item.o+"|"+item.event;
      const u=new URL(location.href);u.search=new URLSearchParams({day:item.d,group,place:item.place});u.hash="";
      const a=link([day(item.d),offices[item.o]||item.o,item.event,item.place,fmt(item.count)+" bulletins"].filter(Boolean).join(" · "),u.href);
      $("matches").append(a);
    }
    $("older").hidden=found.length<=limit;
  }
  $("history").oninput=()=>{limit=8;search()};
  $("older").onclick=()=>{limit+=12;search()};
  search();
  options(p.get("group") || "CWTO|snowfall", p.get("place"), p.get("at"));
}
import { project as projectMap } from "./model.mjs";
let initialised=false;
function switchArchive(view){
  const isUK = view === "uk", polar = view === "polar";
  $("canada").hidden=isUK || polar;
  $("britain").hidden=!isUK;
  $("polar").hidden=!polar;
  $("can-open").setAttribute("aria-pressed",String(!isUK && !polar));
  $("uk-open").setAttribute("aria-pressed",String(isUK));
  $("polar-open").setAttribute("aria-pressed",String(polar));
  if (polar) {
    $("canada").dispatchEvent(new Event("leave"));
    stopUK();
    if(query().get("view") !== "polar") history.replaceState(null, "", $("polar-link").href || "?view=polar");
    showPolar();
    return;
  }
  if(isUK){
    $("canada").dispatchEvent(new Event("leave"));
    history.replaceState(null,"",$("uk-link").href||"?view=uk");
    showUK();
  }else{
    stopUK();
    if(!initialised){
      if(query().has("view")) history.replaceState(null,"",location.pathname);
      initialised=true;
      start().catch(fail);
    }else history.replaceState(null,"",$("share").href||location.pathname);
  }
}
$("can-open").onclick=()=>switchArchive("canada");
$("uk-open").onclick=()=>switchArchive("uk");
$("polar-open").onclick=()=>switchArchive("polar");
switchArchive(query().get("view"));
