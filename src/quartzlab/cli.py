"""Terminal replay and local instrument entry point."""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .analysis import analyze, section
from .recording import dump, load
from .synthetic import KINDS, demo


def render(report, selected, *, charts=True):
    rows = report["frames"]
    if not 0 <= selected < len(rows):
        raise ValueError(f"choose frame 0..{len(rows) - 1}")
    f = rows[selected]
    text = [
        "QuartzLab   /   RX only   /   offline replay",
        (
            f"{report['samples']:,} samples at {report['rate_hz']:g} S/s    "
            f"{report['missing_samples']:,} missing    {len(rows)} frames"
        ),
        "Valid   " + "   ".join(f"{k} {v}" for k, v in report["valid_counts"].items()),
    ]
    if report["first_frame"]:
        text.append(
            f"View starts at file frame {report['first_frame']}, {report['file_time_s']:.3f} s. Times below are relative."
        )
    for h in report["history"]:
        events = ", ".join(h["events"])
        text.append(f"{h['time_s']:9.3f} s   #{h['frame']:<5} {h['state']}  {events}".rstrip())
    text += [
        "",
        f"Frame {selected}   {f['time_s']:.3f} s   sample {f['sample']}   "
        + (", ".join(f["flags"]) or "calibrated"),
    ]
    if charts and f.get("spectrum"):
        bins = f["spectrum"]
        text.append("Spectrum   dBFS   low to high")
        for level in range(0, -81, -10):
            text.append(f"{level:4}  " + "".join("█" if x >= level else " " for x in bins))
        text.append("Waterfall   oldest first")
        for row in rows[max(0, selected - 11) : selected + 1]:
            if row["missing_before"]:
                text.append(f"      [gap of {row['missing_before']} samples]")
            text.append(
                f"{row['index']:4}  "
                + "".join(
                    " .:-=+*#%@"[max(0, min(9, int((x + 80) / 8)))] for x in row.get("spectrum", [])
                )
            )
    if f.get("raw_hz") is not None:
        text.append(f"Observed {f['raw_hz']:+.4f} Hz relative to tune")
    ref = f["reference"]
    if ref.get("correction_hz") is not None:
        text.append(
            f"Receiver {ref['correction_hz']:+.4f} Hz    "
            f"baseline {ref['baseline_hz']:+.2f} Hz    limit {ref['limit_hz']:.2f} Hz"
        )
    if f["estimate"]:
        a = f["estimate"]
        text.append(
            f"Frequency {f['frequency_hz']:.5f} ± {1.96 * a['sigma']:.5f} Hz "
            f"(k=1.96, n={a['valid']})"
        )
    else:
        text.append("Frequency withheld")
    if f["valid"]["drift"]:
        text.append(
            f"Source slope {f['drift_hz_s']:+.4f} ± {1.96 * f['drift_sigma_hz_s']:.4f} Hz/s"
        )
    else:
        text.append("Source slope withheld")
    if f["valid"]["modulation"]:
        text.append(f"Modulation {f['modulation']}    carrier SNR {f['snr_db']:.2f} dB")
    occ = report["occupancy"]
    if occ["fraction"] is not None:
        a, b = occ["bounds"]
        text.append(
            f"Observed occupancy {occ['fraction']:.2%}   missing-data bounds {a:.2%}–{b:.2%}"
        )
    return "\n".join(text)


def parser():
    p = argparse.ArgumentParser(
        prog="quartzlab", description="Receive-only RF measurement and replay"
    )
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(required=True, dest="command")
    d = sub.add_parser("demo", help="create a synthetic SigMF bundle in a new directory")
    d.add_argument("directory")
    d.add_argument("--seed", type=int, default=712)
    d.add_argument(
        "--kind",
        choices=KINDS,
        default="drift",
    )
    r = sub.add_parser("replay", help="analyze a controlled SigMF recording")
    r.add_argument("path")
    r.add_argument("--frame", type=int, default=0)
    r.add_argument("--target-hz", type=float, help="fixed channel offset relative to tune")
    r.add_argument("--no-chart", action="store_true")
    mode = r.add_mutually_exclusive_group()
    mode.add_argument("--json", action="store_true")
    mode.add_argument(
        "--jsonl", action="store_true", help="stream every frame with bounded storage"
    )
    m = sub.add_parser("monitor", help="RTL-SDR controlled RX, aggregate output only")
    m.add_argument("--authorized-controlled", action="store_true")
    m.add_argument("--center-hz", type=float, required=True)
    m.add_argument("--rate-hz", type=float, default=2048000)
    m.add_argument("--blocks", type=int, default=64)
    m.add_argument("--capacity", type=int, default=8)
    m.add_argument("--size", type=int, default=16384, help="samples per block, a multiple of 512")
    m.add_argument("--gain-db", type=float, help="requested receiver gain in dB")
    m.add_argument("--target-hz", type=float, help="measure a fixed channel relative to tune")
    m.add_argument("--span-hz", type=float, help="channel half-width in Hz")
    view = sub.add_parser("serve", help="open a read-only loopback API and instrument")
    view.add_argument("path", nargs="?", help="SigMF path or bundle, default synthetic example")
    view.add_argument("--port", type=int, default=0, help="0 selects a free port")
    page = sub.add_parser("html", help="save an interactive replay for offline use")
    page.add_argument("output", help="new HTML file")
    page.add_argument("path", nargs="?", help="optional SigMF or bundle path")
    for command in (r, view, page):
        command.add_argument(
            "--first",
            type=int,
            default=0,
            help="start at file frame N, preserving integration history",
        )
        command.add_argument("--count", type=int, help="limit output to this many frames")
    return p


def main(argv=None):
    p = parser()
    a = p.parse_args(argv)
    try:
        if a.command == "demo":
            print(demo(a.directory, a.seed, a.kind))
        elif a.command == "replay":
            rec = load(a.path)
            if a.target_hz is not None and a.target_hz != rec.plan.get("target_hz"):
                if rec.plan.get("calibrations"):
                    print("Channel changed. Prior certificates do not apply.", file=sys.stderr)
                    rec.plan["calibrations"] = []
                rec.plan["target_hz"] = a.target_hz
            if a.jsonl:
                for row in section(rec, first=a.first, count=a.count):
                    print(json.dumps(row, sort_keys=True, allow_nan=False))
            else:
                result = analyze(
                    rec, first=a.first, count=a.count, trace_bins=0 if a.json or a.no_chart else 72
                )
                print(dump(result) if a.json else render(result, a.frame, charts=not a.no_chart))
        elif a.command == "html":
            from .server import standalone

            print(standalone(a.output, a.path, first=a.first, count=a.count))
        elif a.command == "serve":
            from .server import serve

            serve(a.path, a.port, first=a.first, count=a.count)
        elif a.command == "monitor":
            from .receiver import monitor

            print(
                dump(
                    monitor(
                        authorized=a.authorized_controlled,
                        center_hz=a.center_hz,
                        rate_hz=a.rate_hz,
                        blocks=a.blocks,
                        capacity=a.capacity,
                        size=a.size,
                        gain_db=a.gain_db,
                        target_hz=a.target_hz,
                        span_hz=a.span_hz,
                    )
                )
            )
    except BrokenPipeError:
        return 0
    except (
        ValueError,
        KeyError,
        TypeError,
        ImportError,
        OSError,
        AttributeError,
        OverflowError,
    ) as e:
        print(f"quartzlab: {e}", file=sys.stderr)
        return 2
    return 0
