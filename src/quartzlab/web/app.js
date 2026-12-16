"use strict";
const $ = (id) => document.getElementById(id);
const format = (x, digits = 0) =>
  Number.isFinite(x)
    ? x.toLocaleString("en-US", {
        minimumFractionDigits: digits,
        maximumFractionDigits: digits,
      })
    : "—";
const unit = (x, suffix, d = 2, sign = false) =>
  Number.isFinite(x)
    ? (sign && x > 0 ? "+" : "") + format(x, d) + " " + suffix
    : "—";
const hz = (x) => unit(x, "Hz", 3, true);
const pct = (x) => (Number.isFinite(x) ? format(100 * x, 1) + "%" : "—");
const sec = (x) => unit(x, "s", 3);
function make(tag, text, into) {
  const elem = document.createElement(tag);
  elem.textContent = text;
  into.appendChild(elem);
  return elem;
}
function readings(id, items) {
  const dl = typeof id === "string" ? $(id) : id;
  dl.replaceChildren();
  for (const [name, value] of items) {
    make("dt", name, dl);
    make("dd", value ?? "—", dl);
  }
}
let run,
  rows,
  idx = 0,
  events = [],
  timer = null,
  markers = [],
  hover = null,
  view = null,
  cache = null;
const accent = "#b8336a",
  wine = "#6b1d3e",
  ink = "#111827",
  muted = "#5f6672",
  grid = "#e5e7eb";
const empty = "—";
function stop() {
  clearTimeout(timer);
  timer = null;
  $("playPath").setAttribute("d", "M5 3l11 7-11 7Z");
  $("play").setAttribute("aria-label", "Play");
}
function play() {
  if (timer !== null) {
    stop();
    return;
  }
  if (idx === rows.length - 1) select(0);
  $("playPath").setAttribute("d", "M5 4H8V16H5ZM12 4H15V16H12Z");
  $("play").setAttribute("aria-label", "Pause");
  let origin = performance.now(),
    at = rows[idx].time_s;
  function advance() {
    if (idx >= rows.length - 1) {
      stop();
      return;
    }
    let ms =
      (1000 * (rows[idx + 1].time_s - at)) / Number($("speed").value) -
      (performance.now() - origin);
    timer = setTimeout(
      () => {
        select(idx + 1, false);
        advance();
      },
      Math.max(1, ms),
    );
  }
  advance();
}
function eventLabel(f, prev) {
  if (f.events.includes("retune")) return "Retuned";
  if (f.events.includes("gap")) return "Sample gap";
  if (f.events.includes("calibration"))
    return f.index ? "Recalibrated" : "Calibration";
  if (f.events.includes("capture")) return "Capture start";
  if (f.level_change_hz != null) return "Offset step";
  const status = f.flags.join(", ");
  if (status === prev?.flags.join(", ")) return null;
  if (status.includes("interference")) return "Unresolved peaks";
  if (status.includes("reference missing")) return "Pilot loss";
  if (status.includes("below threshold")) return "Below threshold";
  return status ? status[0].toUpperCase() + status.slice(1) : "Recovered";
}
function setup() {
  rows = run.frames;
  const args = new URLSearchParams(location.search);
  $("source").textContent = run.source;
  $("duration").textContent =
    format(rows.length) + " frames · " + sec(run.duration_s);
  $("total").textContent = "/ " + sec(run.duration_s);
  $("seek").max = rows.length - 1;
  $("seek").disabled = rows.length === 1;
  $("play").disabled = rows.length === 1;
  $("jump").replaceChildren();
  rows.forEach((f, i) => {
    let label = eventLabel(f, rows[i - 1]);
    if (!label) return;
    const button = make("button", "", $("events"));
    const time = format(f.time_s, 3);
    make("time", time, button);
    make("span", label, button);
    button.title = label + " at " + sec(f.time_s);
    button.onclick = () => select(i);
    make("option", time + " · " + label, $("jump")).value = i;
    events.push({ i, button });
  });
  $("jump").onchange = (e) => select(+e.target.value);
  $("nframes").textContent = "Of " + format(rows.length) + " recorded frames";
  for (const [key, title] of Object.entries({
    frequency: "Frequency",
    drift: "Drift",
    occupancy: "Occupancy",
    modulation: "Modulation",
    quality: "Signal quality",
  })) {
    const count = run.valid_counts[key];
    const item = make("div", "", $("counts"));
    make("span", title, item);
    make("strong", format(count), item);
    const bar = make("progress", "", item);
    bar.max = rows.length;
    bar.value = count;
    bar.setAttribute("aria-label", title);
  }
  const o = run.occupancy;
  $("coverage").textContent =
    (o.fraction === null
      ? "Channel occupancy needs a fixed target."
      : "Observed occupancy " +
        pct(o.fraction) +
        " · Bounds including unknown time " +
        pct(o.bounds[0]) +
        " to " +
        pct(o.bounds[1])) +
    " · " +
    format(run.missing_samples) +
    " missing samples";
  const samples = rows.filter((r) => r.spectrum);
  const n = samples[0]?.spectrum.length || run.plan.frame_size;
  const noise = samples.map((r) => r.noise_bin_dbfs).sort((a, b) => a - b);
  const low = Math.max(
    -180,
    Math.min(
      -40,
      20 * Math.floor(((noise[Math.floor(noise.length / 2)] ?? -60) - 12) / 20),
    ),
  );
  const high = Math.max(
    0,
    ...samples.map((r) => 20 * Math.ceil(Math.max(...r.spectrum) / 20)),
  );
  view = { n, low, high, lo: 0, hi: n };
  $("floor").textContent = low + " dBFS";
  $("ceiling").textContent = high;
  const sc = $("scale").getContext("2d");
  for (let x = 0; x < 96; x++) {
    sc.fillStyle = "rgb(" + rgb(x / 95).join(",") + ")";
    sc.fillRect(x, 0, 1, 8);
  }
  $("work").hidden = false;
  $("export").disabled = false;
  $("prev").onclick = () => select(idx - 1);
  $("next").onclick = () => select(idx + 1);
  $("play").onclick = play;
  $("seek").oninput = (e) => select(+e.target.value);
  $("speed").onchange = () => {
    if (timer !== null) {
      stop();
      play();
    }
  };
  $("zoom").onchange = () => {
    cache = null;
    if (Number($("zoom").value) === 1) view.center = null;
    else if (markers.length) view.center = frequency(markers[0]);
    markers = [];
    draw();
  };
  $("mode").onchange = draw;
  $("trend").onchange = drawClock;
  if (!run.plan.calibrations.length) $("trend").value = "snr";
  $("clear").onclick = () => {
    markers = [];
    hover = null;
    draw();
  };
  $("spectrum").onpointermove = (e) => {
    hover = binAt(e);
    drawSpectrum();
  };
  $("spectrum").onpointerleave = () => {
    hover = null;
    drawSpectrum();
  };
  $("spectrum").onclick = (e) => {
    if (!rows[idx].spectrum) return;
    if (markers.length === 2) markers = [];
    markers.push(binAt(e));
    hover = null;
    drawSpectrum();
  };
  $("clock").onclick = (e) =>
    seekTime((e.offsetX - 40) / (e.target.clientWidth - 56));
  $("waterfall").onclick = (e) =>
    seekTime((e.offsetY - 8) / (e.target.clientHeight - 32));
  $("info").onclick = $("details").onclick = () => modal("recording");
  $("keys").onclick = () => modal("keys");
  $("export").onclick = () => modal("export");
  $("more").onclick = () => modal("frame");
  $("close").onclick = () => $("dialog").close();
  document.addEventListener("keydown", (e) => {
    if (
      $("dialog").open ||
      e.ctrlKey ||
      e.altKey ||
      e.metaKey ||
      e.target.matches("input,select")
    )
      return;
    if (e.key === " " && e.target.matches("button")) return;
    const action = {
      ArrowLeft: () => select(idx - 1),
      ArrowRight: () => select(idx + 1),
      Home: () => select(0),
      End: () => select(rows.length - 1),
      " ": play,
      "?": () => modal("keys"),
      Escape: () => $("clear").click(),
    }[e.key];
    if (action) {
      e.preventDefault();
      action();
    }
  });
  let first = 0;
  if (!run.first_frame && run.source === "Synthetic experiment") {
    const drift = rows.findIndex((f) => f.reference.state === "receiver drift");
    first = Math.max(0, drift - 1);
  }
  if (/^\d+$/.test(args.get("frame") || "")) first = Number(args.get("frame"));
  select(first);
  new ResizeObserver(() => {
    cache = null;
    draw();
  }).observe($("spectrum").parentElement);
}
function seekTime(percent) {
  const t = percent * run.duration_s;
  const i = rows.findIndex((f) => t < f.time_s + f.samples / run.rate_hz);
  select(i < 0 ? rows.length - 1 : i);
}
function select(index, pause = true) {
  if (pause) stop();
  idx = Math.min(rows.length - 1, Math.max(0, index));
  const f = rows[idx],
    ref = f.reference,
    a = f.estimate;
  $("seek").value = idx;
  $("time").textContent = sec(f.time_s);
  $("seek").setAttribute(
    "aria-valuetext",
    "Frame " + idx + " at " + sec(f.time_s),
  );
  $("index").textContent = "Frame " + format(idx);
  $("prev").disabled = idx === 0;
  $("next").disabled = idx === rows.length - 1;
  $("context").textContent =
    (f.center_hz == null
      ? "Center unknown"
      : unit(f.center_hz / 1e6, "MHz", 6) + " center") +
    " · " +
    unit(run.rate_hz, "S/s", Number.isInteger(run.rate_hz) ? 0 : 2) +
    " · " +
    unit(run.rate_hz / run.plan.frame_size, "Hz/bin", 2);
  if (run.first_frame)
    $("context").textContent += " · View starts at " + sec(run.file_time_s);
  const moment = events.filter((e) => e.i <= idx).at(-1);
  for (let e of events)
    e.button.setAttribute("aria-current", String(e === moment));
  if (moment) $("jump").value = moment.i;
  const ok = f.valid.frequency;
  $("status").textContent = ok
    ? "Calibrated"
    : f.valid.quality
      ? "Partial"
      : "Limited";
  $("status").className =
    "tag " + (ok ? "" : f.valid.quality ? "partial" : "hold");
  $("frequency").textContent = ok ? unit(f.frequency_hz, "Hz", 3) : "Withheld";
  $("frequency").className = ok ? "" : "hold";
  $("uncertainty").textContent = ok
    ? "±" +
      unit(1.96 * a.sigma, "Hz", 3) +
      " · k = 1.96 · " +
      a.valid +
      " valid" +
      (f.level_change_hz == null ? "" : " · Step " + hz(f.level_change_hz))
    : f.flags.map((s) => s[0].toUpperCase() + s.slice(1)).join(" · ");
  $("mobileFrequency").textContent = ok
    ? $("frequency").textContent
    : "Frequency withheld";
  $("mobileState").textContent = ok
    ? "±" + unit(a.sigma * 1.96, "Hz", 3)
    : $("uncertainty").textContent;
  $("compact").classList.toggle("limited", !ok);
  const valid = f.valid.quality;
  readings("metrics", [
    ["Observed offset", hz(f.raw_hz)],
    [
      "Source drift",
      f.valid.drift ? unit(f.drift_hz_s, "Hz/s", 3, true) : empty,
    ],
    [
      "Channel",
      f.occupied === null
        ? "Unknown"
        : f.occupied
          ? "Occupied"
          : "Below threshold",
    ],
    ["Modulation", f.valid.modulation ? f.modulation : empty],
    ["Carrier SNR", valid ? unit(f.snr_db, "dB", 1) : empty],
    ["Channel power", valid ? unit(f.power_dbfs, "dBFS", 1) : empty],
    ["99% bandwidth", valid ? unit(f.obw99_hz, "Hz", 1) : empty],
    ["Clipped samples", pct(f.clip_fraction)],
  ]);
  readings("reference", [
    ["Pilot state", ref.state[0].toUpperCase() + ref.state.slice(1)],
    ["Receiver error", hz(ref.correction_hz)],
    ["Error σ", unit(ref.sigma_hz, "Hz", 3)],
    ["Baseline", hz(ref.baseline_hz)],
    [
      "Allowed shift",
      ref.limit_hz == null ? empty : "±" + unit(ref.limit_hz, "Hz", 2),
    ],
    ["Clock scale", unit(ref.scale_ppm, "ppm", 2, true)],
    ["Age", Number.isFinite(ref.age_s) ? sec(ref.age_s) : empty],
  ]);
  draw();
}
function setupCanvas(id) {
  const c = $(id),
    w = c.clientWidth,
    h = c.clientHeight;
  const d = Math.min(2, devicePixelRatio || 1);
  if (c.width !== Math.round(w * d)) c.width = Math.round(w * d);
  if (c.height !== Math.round(h * d)) c.height = Math.round(h * d);
  const p = c.getContext("2d");
  p.setTransform(d, 0, 0, d, 0, 0);
  p.clearRect(0, 0, w, h);
  p.font = '12px "DM Sans", sans-serif';
  p.textBaseline = "middle";
  return { c, w, h, p, left: 40, right: w - 16, width: w - 56 };
}
function line(p, x1, y1, x2, y2, color = grid, width = 1) {
  p.strokeStyle = color;
  p.lineWidth = width;
  p.beginPath();
  p.moveTo(x1, y1);
  p.lineTo(x2, y2);
  p.stroke();
}
function label(p, text, x, y, align = "right", color = muted) {
  p.fillStyle = color;
  p.textAlign = align;
  p.fillText(text, x, y);
}
const bound = (x, a, b) => Math.max(a, Math.min(x, b));
const frequency = (k) => (k / view.n - 0.5) * run.rate_hz;
const offsetBin = (x) => (x / run.rate_hz + 0.5) * view.n;
function binAt(event) {
  const pos = (event.offsetX - 40) / (event.target.clientWidth - 56);
  return bound(
    Math.floor(view.lo + pos * (view.hi - view.lo)),
    view.lo,
    view.hi - 1,
  );
}
function colorAt(x, a, b) {
  return a.map((v, i) => Math.round(v + (b[i] - v) * x));
}
function rgb(x) {
  const colors = [
    [248, 246, 248],
    [235, 223, 230],
    [221, 159, 186],
    [184, 51, 106],
    [105, 23, 57],
    [40, 10, 26],
  ];
  const pos = bound(x, 0, 1) * 5,
    i = Math.min(4, Math.floor(pos));
  return colorAt(pos - i, colors[i], colors[i + 1]);
}
function modeTrace() {
  const mode = $("mode").value;
  let data = rows[idx].spectrum;
  if (!data || mode === "1") return data;
  const hold = mode === "hold",
    step = hold ? rows.length : Number(mode);
  let selected = [data];
  for (let i = idx - 1; i >= Math.max(0, idx - step + 1); i--) {
    if (!rows[i].spectrum || rows[i + 1].events.length) break;
    selected.push(rows[i].spectrum);
  }
  if (selected.length === 1) return data;
  if (hold)
    return data.map((x, i) =>
      selected.reduce((max, s) => Math.max(max, s[i]), x),
    );
  return data.map(
    (_, k) =>
      10 *
      Math.log10(
        selected.reduce((a, s) => a + 10 ** (s[k] / 10), 0) / selected.length,
      ),
  );
}
function drawSpectrum() {
  const { p, w, h, left, width, right } = setupCanvas("spectrum");
  const f = rows[idx],
    a = modeTrace();
  const { lo, hi, low, high } = view;
  const top = 16,
    bottom = h - 8;
  const x = (k) => left + (width * (k - lo)) / (hi - lo);
  const y = (v) =>
    bottom - (bottom - top) * bound((v - low) / (high - low), 0, 1);
  if (f.target_hz != null) {
    let start = bound(offsetBin(f.target_hz - f.span_hz), lo, hi);
    let end = bound(offsetBin(f.target_hz + f.span_hz), lo, hi);
    p.fillStyle = "#fdf2f7";
    p.fillRect(x(start), top, x(end) - x(start), bottom - top);
  }
  for (let i = 0; i <= 4; i++) {
    const n = low + ((high - low) * i) / 4;
    line(p, left, y(n), right, y(n));
    label(p, format(n), left - 8, y(n));
  }
  $("clear").disabled = markers.length === 0;
  if (!a) {
    label(p, "No complete frame", w / 2, h / 2, "center");
    $("cursor").textContent = "No spectrum available";
    return;
  }
  p.lineWidth = 1.25;
  p.strokeStyle = accent;
  p.beginPath();
  for (let k = lo; k < hi; k++) {
    if (k === lo) p.moveTo(x(k), y(a[k]));
    else p.lineTo(x(k), y(a[k]));
  }
  p.stroke();
  const pilots =
    run.plan.calibrations.find((c) => c.at === f.reference.certificate_at)
      ?.pilots_hz || [];
  const labels = pilots.map((v, i) => [offsetBin(v), "R" + (i + 1)]);
  if (f.raw_hz != null) labels.push([offsetBin(f.raw_hz), "Signal"]);
  for (const [k, text] of labels) {
    if (k >= lo && k < hi)
      label(p, text, bound(x(k), left + 16, right - 16), 7, "center", wine);
  }
  const markerText = (k, n) =>
    (n || "") +
    (view.n < run.plan.frame_size ? "≈" : "") +
    unit(frequency(k), "Hz", 1, true) +
    " · " +
    unit(a[k], "dBFS", 1);
  const points = markers.slice();
  if (hover != null && !markers.includes(hover) && markers.length < 2)
    points.push(hover);
  points.forEach((k, i) => {
    if (k < lo || k >= hi) return;
    line(p, x(k), top, x(k), bottom, ink);
    p.fillStyle = ink;
    p.beginPath();
    p.arc(x(k), y(a[k]), 3, 0, 2 * Math.PI);
    p.fill();
    if (i < markers.length)
      label(p, i ? "B" : "A", x(k) + 4, top + 8, "left", ink);
  });
  let text = points
    .map((k, i) => markerText(k, points.length === 1 ? "" : i ? "B " : "A "))
    .join("  /  ");
  if (points.length === 2)
    text +=
      "  /  Δ " +
      unit(frequency(points[1]) - frequency(points[0]), "Hz", 1, true) +
      " · " +
      unit(a[points[1]] - a[points[0]], "dB", 1, true);
  $("cursor").textContent =
    text || "Select two bins to compare · Zoom centers on the first marker";
}
function drawWaterfall() {
  const { c, p, w, h, left, width, right } = setupCanvas("waterfall");
  const { lo, hi, low, high } = view;
  const top = 8,
    bottom = h - 24;
  const y = (t) => top + (t / run.duration_s) * (bottom - top);
  const key = [lo, hi, c.width, c.height, devicePixelRatio].join("/");
  if (cache?.key !== key) {
    const image = document.createElement("canvas");
    image.width = hi - lo;
    image.height = rows.length;
    const ctx = image.getContext("2d"),
      data = ctx.createImageData(image.width, image.height);
    const lut = Array.from({ length: 256 }, (_, i) => rgb(i / 255));
    rows.forEach((row, i) => {
      if (!row.spectrum) return;
      for (let j = lo; j < hi; j++) {
        const color =
          lut[
            bound(
              Math.round((255 * (row.spectrum[j] - low)) / (high - low)),
              0,
              255,
            )
          ];
        let off = ((hi - lo) * i + (j - lo)) * 4;
        for (let k = 0; k < 3; k++) data.data[off + k] = color[k];
        data.data[off + 3] = 255;
      }
    });
    ctx.putImageData(data, 0, 0);
    cache = { key, image };
  }
  p.imageSmoothingEnabled = false;
  p.fillStyle = grid;
  p.fillRect(left, top, width, bottom - top);
  for (const row of rows) {
    const a = y(row.time_s),
      b = y(row.time_s + row.samples / run.rate_hz);
    if (row.spectrum)
      p.drawImage(cache.image, 0, row.index, hi - lo, 1, left, a, width, b - a);
    if (row.missing_before) {
      const start = y(row.time_s - row.missing_before / run.rate_hz);
      p.fillStyle = "#ffffff";
      p.fillRect(left, start, width, a - start);
      if (a - start >= 2)
        line(p, left, (a + start) / 2, right, (a + start) / 2, muted);
    }
  }
  for (let i = 0; i <= 4; i++) {
    const time = (run.duration_s * i) / 4;
    label(p, format(time, run.duration_s >= 10 ? 1 : 2), left - 8, y(time));
  }
  let tickCount = width < 420 ? 2 : 4;
  for (let i = 0; i <= tickCount; i++) {
    const value = frequency(lo + ((hi - lo) * i) / tickCount);
    label(
      p,
      format(value, Math.abs(frequency(hi) - frequency(lo)) < 10 ? 2 : 0),
      left + (width * i) / tickCount,
      h - 10,
      i === 0 ? "left" : i === tickCount ? "right" : "center",
    );
  }
  const cursor = y(rows[idx].time_s);
  line(p, left, cursor, right, cursor, ink, 1.5);
  p.fillStyle = ink;
  p.beginPath();
  p.moveTo(left - 5, cursor - 4);
  p.lineTo(left + 2, cursor);
  p.lineTo(left - 5, cursor + 4);
  p.fill();
}
function drawClock() {
  const { p, w, h, left, width, right } = setupCanvas("clock");
  const mode = $("trend").value;
  const captions = {
    clock: "Hz · Calibration limits shaded",
    source: "Hz from target · ±1.96σ",
    drift: "Hz/s · ±1.96σ",
    snr: "dB · Valid frames only",
    power: "dBFS · Valid frames only",
  };
  $("rangeLegend").textContent = captions[mode];
  $("clock").setAttribute(
    "aria-label",
    $("trend").selectedOptions[0].textContent + " over time. " + captions[mode],
  );
  let series = rows.map((f) => {
    let r = f.reference,
      value = null,
      sd = null,
      lo = null,
      hi = null;
    if (mode === "clock") {
      value = r.correction_hz;
      if (
        r.limit_hz != null &&
        !["tuning changed", "certificate expired"].includes(r.state)
      ) {
        lo = r.baseline_hz - r.limit_hz;
        hi = r.baseline_hz + r.limit_hz;
      }
    } else if (mode === "source" && f.valid.frequency) {
      value = f.estimate.value - f.target_hz;
      sd = f.estimate.sigma;
    } else if (mode === "drift" && f.valid.drift) {
      value = f.drift_hz_s;
      sd = f.drift_sigma_hz_s;
    } else if (mode === "snr" && f.valid.quality) value = f.snr_db;
    else if (mode === "power" && f.valid.quality) value = f.power_dbfs;
    if (sd != null) {
      lo = value - 1.96 * sd;
      hi = value + 1.96 * sd;
    }
    return { f, value, lo, hi };
  });
  const values = series
    .flatMap((r) => [r.value, r.lo, r.hi])
    .filter(Number.isFinite);
  if (!values.length) {
    label(
      p,
      mode === "clock" ? "No reference data" : "No valid measurements",
      w / 2,
      h / 2,
      "center",
    );
    $("rangeLegend").textContent = "No available data";
    return;
  }
  let ymin = Math.min(...values),
    ymax = Math.max(...values);
  if (mode === "clock" || mode === "drift") {
    ymin = Math.min(0, ymin);
    ymax = Math.max(0, ymax);
  }
  if (ymax === ymin) {
    ymin -= 1;
    ymax += 1;
  }
  const range = ymax - ymin;
  const factor = 10 ** Math.floor(Math.log10(range / 4));
  const step =
    ([1, 2, 2.5, 5, 10].find((n) => n * factor >= range / 4) || 10) * factor;
  const low = Math.floor(ymin / step) * step,
    high = Math.ceil(ymax / step) * step;
  const x = (t) => left + (width * t) / run.duration_s,
    y = (v) => h - 24 - ((h - 34) * (v - low)) / (high - low);
  const decimals = Math.min(
    6,
    Math.max(0, Math.ceil(-Math.log10(step)) + (step % 1 !== 0 ? 1 : 0)),
  );
  for (const { f, lo, hi } of series)
    if (lo != null) {
      let a = y(hi),
        b = y(lo);
      p.fillStyle = mode === "clock" ? "#fcecf3" : "#f8dbe8";
      p.fillRect(
        x(f.time_s),
        a,
        (width * f.samples) / run.rate_hz / run.duration_s,
        Math.max(0.5, b - a),
      );
    }
  for (let j = 0; j <= Math.round((high - low) / step); j++) {
    const value = low + j * step;
    line(p, left, y(value), right, y(value));
    const caption = format(value, decimals);
    label(
      p,
      caption.length > 6 ? value.toExponential(0) : caption,
      left - 8,
      y(value),
    );
  }
  let last = null;
  for (const { f, value } of series) {
    if (value == null) {
      last = null;
      continue;
    }
    if (f.events.length || (f.level_change_hz != null && mode !== "clock"))
      last = null;
    const a = x(f.time_s),
      b = y(value);
    const color =
      mode === "clock" && f.reference.state !== "calibrated" ? wine : accent;
    if (last) line(p, last[0], last[1], a, b, color, 2);
    else line(p, a, b, a + 1, b, color, 2);
    if (f.index === idx) {
      p.fillStyle = wine;
      p.beginPath();
      p.arc(a, b, 4, 0, Math.PI * 2);
      p.fill();
    }
    last = [a, b];
  }
  const ticks = width < 450 ? 3 : 5;
  for (let j = 0; j <= ticks; j++) {
    let t = (j * run.duration_s) / ticks;
    label(
      p,
      unit(t, "s", run.duration_s > 2 ? 1 : 3),
      x(t),
      h - 9,
      j === 0 ? "left" : j === ticks ? "right" : "center",
    );
  }
  let marker = x(rows[idx].time_s);
  line(p, marker, 4, marker, h - 24, ink);
}
function draw() {
  const zoom = Number($("zoom").value),
    span = Math.max(8, Math.floor(view.n / zoom));
  const target = view.center ?? run.plan.target_hz ?? 0;
  view.lo = bound(Math.floor(offsetBin(target) - span / 2), 0, view.n - span);
  view.hi = view.lo + span;
  drawSpectrum();
  drawWaterfall();
  drawClock();
}
function exportCSV() {
  const keys = [
    "index",
    "file_frame",
    "file_time_s",
    "sample",
    "time_s",
    "samples",
    "missing_before",
    "raw_hz",
    "frequency_hz",
    "drift_hz_s",
    "drift_sigma_hz_s",
    "occupied",
    "modulation",
    "snr_db",
    "obw99_hz",
    "clip_fraction",
  ];
  const fields = [
    "estimate_sigma_hz",
    "valid_in_window",
    "receiver_error_hz",
    "valid_frequency",
    "valid_drift",
    "valid_occupancy",
    "valid_modulation",
    "valid_quality",
    "flags",
  ];
  return (
    [
      keys.concat(fields).join(","),
      ...rows.map((r) =>
        [
          ...keys.map((k) => r[k]),
          r.estimate?.sigma,
          r.estimate?.valid,
          r.reference.correction_hz,
          r.valid.frequency,
          r.valid.drift,
          r.valid.occupancy,
          r.valid.modulation,
          r.valid.quality,
          r.flags.join(" | "),
        ].join(","),
      ),
    ].join("\n") + "\n"
  );
}
const links = [];
function modal(type) {
  stop();
  const body = $("body");
  body.replaceChildren();
  while (links.length) URL.revokeObjectURL(links.pop());
  const title = $("title");
  const f = rows[idx],
    r = f.reference;
  function add(items) {
    readings(make("dl", "", body), items);
  }
  if (type === "export") {
    title.textContent = "Export analysis";
    make(
      "p",
      "Save measurements and validity decisions for all frames. JSON also includes the spectral traces and calibration plan.",
      body,
    );
    for (const [name, data, mime] of [
      ["JSON", JSON.stringify(run), "application/json"],
      ["CSV", exportCSV(), "text/csv"],
    ]) {
      const link = make("a", "Download " + name, body);
      link.className = "download";
      link.download = "quartzlab." + name.toLowerCase();
      link.href = URL.createObjectURL(new Blob([data], { type: mime }));
      links.push(link.href);
    }
  } else if (type === "keys") {
    title.textContent = "Keyboard shortcuts";
    add([
      ["Space", "Play or pause"],
      ["Left / right", "Step one frame"],
      ["Home / End", "First / last frame"],
      ["Escape", "Clear markers or close"],
      ["?", "Show shortcuts"],
    ]);
    make(
      "p",
      "Select the waterfall or the receiver error plot to seek. Select the spectrum twice to measure the difference between displayed bins.",
      body,
    );
  } else if (type === "recording") {
    title.textContent = "Recording details";
    add([
      ["Source", run.source],
      ["Encoding", run.encoding],
      ["Samples", format(run.samples)],
      ["Missing", format(run.missing_samples)],
      ["Sample rate", unit(run.rate_hz, "S/s", 2)],
      ["Frame size", format(run.plan.frame_size)],
      ["Target", hz(run.plan.target_hz)],
      ["Integration limit", format(run.plan.capacity) + " frames"],
      ["Correlation", format(run.plan.rho, 3)],
    ]);
    make("h3", "Calibration history", body);
    if (!run.plan.calibrations.length)
      make("p", "No calibration certificates supplied", body);
    for (const c of run.plan.calibrations)
      make(
        "p",
        "At sample " +
          format(c.at) +
          " · Pilots " +
          c.pilots_hz.map(hz).join(" and ") +
          " · Baseline " +
          hz(c.baseline_hz) +
          " · Valid for " +
          sec(c.max_age_s),
        body,
      );
    make("h3", "Data SHA-512", body);
    make("p", run.sha512, body);
    make("h3", "Configuration SHA-256", body);
    make("p", run.configuration_sha256, body);
  } else {
    title.textContent = "Frame " + idx + " · " + sec(f.time_s);
    make(
      "p",
      f.flags.join(" · ") || "Calibrated within the stated reference model",
      body,
    );
    add([
      ["File frame", format(f.file_frame)],
      ["File time", sec(f.file_time_s)],
      ["File sample", format(f.sample)],
      ["Stream sample", format(f.stream_sample)],
      ["Samples", format(f.samples)],
      ["Missing before", format(f.missing_before)],
      ["Raw frequency σ", unit(f.raw_sigma_hz, "Hz", 4)],
      ["Corrected offset", hz(f.corrected_hz)],
      ["Estimate model", f.estimate?.mode],
      ["Estimate σ", unit(f.estimate?.sigma, "Hz", 4)],
      ["Source slope σ", unit(f.drift_sigma_hz_s, "Hz/s", 4)],
      ["Receiver slope", unit(r.rate_hz_s, "Hz/s", 3, true)],
      ["Reference σ", unit(r.sigma_hz, "Hz", 4)],
      ["Drift margin", hz(r.margin_hz)],
      ["Scale σ", unit(r.scale_sigma_ppm, "ppm", 2)],
      ["Clock slope σ", unit(r.rate_sigma_hz_s, "Hz/s", 4)],
      ["Reference model", r.model],
      ["Shared floor", unit(r.common_sigma_hz, "Hz", 4)],
      ["Measured pilots", r.pilot_hz?.map(hz).join(" / ") || empty],
      ["Noise per bin", unit(f.noise_bin_dbfs, "dBFS")],
      ["Detection threshold", unit(f.threshold_dbfs, "dBFS")],
      ["Mirror level", unit(f.image_dbc, "dBc")],
      ["Modulation rate", unit(f.modulation_hz, "Hz", 2)],
      ["AM depth", pct(f.am_depth)],
    ]);
    if (f.ambiguity?.length)
      make(
        "p",
        f.ambiguity.map((s) => s[0].toUpperCase() + s.slice(1)).join(". ") +
          ".",
        body,
      );
    make(
      "p",
      "σ is one model standard error. Signal classes describe spectral patterns. Overlapping tones can mimic modulation.",
      body,
    );
  }
  $("dialog").showModal();
}
async function initialize() {
  try {
    const embedded = $("replay-data");
    if (embedded) run = JSON.parse(embedded.textContent);
    else {
      const response = await fetch("/v1/replay");
      if (!response.ok) throw Error("The local replay is unavailable");
      run = await response.json();
    }
    await document.fonts.ready;
    setup();
  } catch (error) {
    $("problem").hidden = false;
    $("problem").textContent = "Cannot load the replay. " + error.message;
    $("context").textContent = "No recording loaded";
  }
}
initialize();
