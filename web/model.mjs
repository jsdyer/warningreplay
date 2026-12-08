export function frames(messages, areas, event, place = "") {
  const live = new Map(),
    history = new Map(),
    out = [];
  for (const m of [...messages].sort(
    (a, b) => a.sent.localeCompare(b.sent) || a.id.localeCompare(b.id),
  )) {
    const changed = new Map();
    for (const [key, x] of live) {
      if (x.info.expires && x.info.expires <= m.sent) live.delete(key);
      else if (
        m.type === "Cancel" &&
        m.refs.some((ref) => ref.split(",")[1] === x.msg.id)
      ) {
        live.delete(key);
        changed.set(key, {
          ...x,
          msg: m,
          info: {
            ...x.info,
            status: "cancelled",
            headline: "Cancellation",
            description: "See the referenced CAP record.",
            instruction: "",
            expires: "",
          },
          previous: x,
        });
      }
    }
    const updates = [];
    for (const i of m.info.filter((i) => i.lang === "en" && i.event === event))
      for (const a of i.areas) {
        const area = areas[a],
          id = area.clc || area.name,
          key = id + "|" + i.code;
        updates.push({
          area,
          id,
          key,
          info: i,
          msg: m,
          previous: history.get(id),
        });
      }
    // A transition and its replacement may appear in the same message.
    updates.sort(
      (a, b) =>
        Number(a.info.status === "active") - Number(b.info.status === "active"),
    );
    for (const x of updates) {
      if (
        m.type !== "Cancel" &&
        x.info.status === "active" &&
        (!x.info.expires || x.info.expires > m.sent)
      )
        live.set(x.key, x);
      else live.delete(x.key);
      changed.set(x.key, x);
      history.set(x.id, x);
    }
    if (
      !changed.size ||
      (place && ![...changed.values()].some((x) => x.area.name === place))
    )
      continue;
    const shown = new Map([...live, ...changed]);
    out.push({
      msg: m,
      shown: [...shown.values()],
      changed: [...changed.values()],
      active: live.size,
    });
  }
  return out;
}
export function project(rings) {
  let x = 180,
    y = 90,
    X = -180,
    Y = -90;
  for (const ring of rings)
    for (const [a, b] of ring) {
      x = Math.min(x, a);
      y = Math.min(y, b);
      X = Math.max(X, a);
      Y = Math.max(Y, b);
    }
  if (x > X) {
    x = -141;
    X = -52;
    y = 42;
    Y = 70;
  }
  const k = Math.cos(((y + Y) * Math.PI) / 360),
    scale = Math.min(
      570 / Math.max(0.25, (X - x) * k),
      350 / Math.max(0.25, Y - y),
    );
  return ([a, b]) => [
    320 + (a - (X + x) / 2) * scale * k,
    215 - (b - (Y + y) / 2) * scale,
  ];
}
