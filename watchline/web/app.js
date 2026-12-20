const $ = (id) => document.getElementById(id);
let data,
  raw,
  selected,
  originLabel,
  serial = 0;
function el(tag, text = "", cls = "") {
  const n = document.createElement(tag);
  n.textContent = text;
  n.className = cls;
  return n;
}
function tab(ev) {
  $("timeline").hidden = !ev;
  $("brief").hidden = ev;
  $("events").classList.toggle("active", ev);
  $("write").classList.toggle("active", !ev);
}
function draw() {
  const cases = data.cases,
    open = cases.filter((x) => x.status === "Open").length;
  $("open").textContent = open;
  $("reviewed").textContent =
    cases.length - open + " of " + cases.length + " reviewed";
  const f = $("filter").value;
  const visible = cases.filter(
    (c) => f === "All cases" || c.status === f || c.severity === f,
  );
  if (!visible.includes(selected)) {
    selected = visible[0];
    tab(true);
  }
  $("list").replaceChildren();
  for (const c of visible) {
    const b = el("button", "", c === selected ? "active" : "");
    const line = el("div", "", "row");
    line.append(
      el("span", c.severity, "pill " + c.severity),
      el("i"),
      el("span", c.time.slice(11, 19) + " UTC", "muted"),
    );
    b.append(
      line,
      el("b", c.title),
      el("span", c.account + " · " + c.status, "muted"),
    );
    b.onclick = () => {
      selected = c;
      tab(true);
      draw();
    };
    $("list").append(b);
  }
  $("case").hidden = !selected;
  if (!selected) {
    $("list").textContent = "No matching cases.";
    return;
  }
  const c = selected;
  $("ref").textContent = c.id + "  /  " + c.account;
  $("level").textContent = c.severity;
  $("level").className = "pill " + c.severity;
  $("title").textContent = c.title;
  $("reason").textContent = c.reason;
  $("check").textContent = c.check;
  $("timeline").replaceChildren();
  for (const e of c.evidence) {
    const d = el("div", "", "event");
    const t = el("time", e.timestamp.slice(11, 19));
    t.title = e.timestamp;
    d.append(
      t,
      el(
        "b",
        e.action.replaceAll("_", " ") +
          (e.size_kib
            ? " · " + e.size_kib.toLocaleString("en-GB") + " KiB"
            : ""),
      ),
      el("span", e.id + " · " + e.device),
    );
    $("timeline").append(d);
  }
  $("timeline").prepend(
    el(
      "p",
      "UTC · " +
        c.evidence[0].timestamp.slice(0, 10) +
        " to " +
        c.time.slice(0, 10),
      "muted",
    ),
  );
  $("status").value = c.status;
  $("notes").value = c.notes;
  $("mode").textContent =
    c.draft?.mode || "Review all draft claims against the event IDs.";
  $("summary").textContent = c.draft?.text || "";
  $("citations").textContent = c.draft?.sources.join(" · ") || "";
  $("generate").textContent = c.working
    ? "Preparing…"
    : data.model_enabled
      ? "Draft with Ollama"
      : "Create local summary";
  $("generate").disabled = !!c.working;
}
async function request(path, body) {
  const res = await fetch(path, { method: "POST", body });
  const result = await res.json();
  if (!res.ok) throw Error(result.detail || "Analysis failed.");
  return result;
}
async function load(file) {
  if (
    data?.cases.some((c) => c.notes || c.status !== "Open" || c.draft) &&
    !confirm(
      "Replace this session? Export first if you need to keep decisions.",
    )
  )
    return;
  const id = ++serial;
  $("error").textContent = "";
  try {
    if (file && file.size > 1500000) throw Error("File exceeds 1.5 MB.");
    const input = file || (await (await fetch("/demo")).blob());
    const result = await request("/analyze", input);
    if (id !== serial) return;
    raw = input;
    data = result;
    originLabel = file ? "Imported JSONL" : "Synthetic demo";
    for (const c of data.cases) {
      c.status = "Open";
      c.notes = "";
      c.draft = null;
    }
    selected = null;
    $("filter").value = "All cases";
    $("source").textContent =
      originLabel.toUpperCase() + " · " + data.start.slice(0, 10) + " UTC";
    $("count").textContent = data.count;
    $("accounts").textContent = data.accounts;
    $("duplicates").textContent = data.duplicates + " duplicate IDs skipped";
    $("high").textContent = data.cases.filter(
      (c) => c.severity === "High",
    ).length;
    $("export").disabled = false;
    draw();
  } catch (e) {
    if (id === serial)
      $("error").textContent =
        e.message + (data ? " Previous results retained." : "");
  }
}
$("status").onchange = () => {
  selected.status = $("status").value;
  draw();
};
$("notes").oninput = () => (selected.notes = $("notes").value);
$("events").onclick = () => tab(true);
$("write").onclick = () => tab(false);
$("filter").onchange = () => {
  if (data) draw();
};
$("generate").onclick = async () => {
  const c = selected;
  c.working = true;
  draw();
  try {
    c.draft = await request("/draft/" + encodeURIComponent(c.id), raw);
  } catch (e) {
    if (selected === c) $("error").textContent = e.message;
  } finally {
    delete c.working;
    if (selected === c) draw();
  }
};
$("export").onclick = () => {
  const link = el("a");
  const report = {
    source: originLabel,
    created: new Date().toISOString(),
    ...data,
  };
  link.href = URL.createObjectURL(
    new Blob(
      [JSON.stringify(report, (k, v) => (k === "working" ? undefined : v), 2)],
      { type: "application/json" },
    ),
  );
  link.download = "watchline-report.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
$("import").onclick = () => $("file").click();
$("file").onchange = (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  if (f) load(f);
};
$("demo").onclick = () => load();
load();
