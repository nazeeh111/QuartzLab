"""Build the full result grid from the original machine-readable holdout report."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORDER = [
    "independent-synthetic",
    "independent-licensed",
    "continuous-synthetic",
    "continuous-licensed",
]


def render(report, recheck):
    lines = [
        "# All held-out measurements",
        "",
        (
            "Read the [interpretation](performance.md) and [protocol](../bench/PROTOCOL.md) first. "
            "Each row has 23,040 digital frames, 480 paired trials and 960 epochs. "
            "Times are penalized means in ms. Coverage is marginal over individual frames. "
            "Widths are full widths in Hz. Bias and RMSE are in Hz. "
            "One CPU, mean CPU µs/frame, wall frames/s, summed peak RSS upper bound in MiB. "
            "The last two columns are descriptive time to ±0.22 Hz and coverage when calibrated and tested only on stationary first epochs. The label outside flags coverage outside the 93–97% band."
        ),
        "",
    ]
    for case in ORDER:
        cand = report["candidates"][case]
        lines.extend(
            [
                "## " + case.replace("-", " · ").capitalize(),
                "",
                "Method | Bias | RMSE | Width | Cover | Misses | ±0.22 | ±0.10 | CPU | Frames/s | MiB | Static ms | Static cover",
                ":--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:",
            ]
        )
        rows = report["scores"][case]
        for key in [cand] + [m for m in rows if m != cand]:
            a = rows[key]
            marker = " (outside)" if abs(a["stationary"]["coverage"] - 0.95) > 0.02 else ""
            name = f"**{key}**" if key == cand else key
            lines.append(
                f"{name} | {a['bias_hz']:+.5f} | {a['rmse_hz']:.4f} | {a['mean_width_hz']:.4f} | "
                f"{a['coverage']:.2%} | {a['missed_coverage']} | {1000 * a['confirmed_s']:.1f} | "
                f"{1000 * a['tight']['confirmed_s']:.1f} | {a['cpu_us_per_frame']:.1f} | "
                f"{a['frames_s']:,.0f} | {a['peak_mib_upper']:.1f} | {1000 * a['stationary']['confirmed_s']:.1f} | {a['stationary']['coverage']:.2%}{marker}"
            )
        lines.extend(
            [
                "",
                "### Time saved against each control",
                "",
                (
                    f"Positive ms favor **{cand}**. Parentheses give simultaneous 95% paired bootstrap "
                    "limits. CPU ratio divides candidate cost by control cost. Eligible requires both "
                    "coverage tests and both compute caps. Close CPU requires a ratio from 0.8 to 1.25 on the original run. The final column gives the range over three shuffled repeat runs."
                ),
                "",
                "Control | ±0.22 Hz | ±0.10 Hz | CPU ratio | Eligible | Close CPU | Repeat ratios",
                ":--|--:|--:|--:|--:|--:|--:",
            ]
        )

        def interval(r):
            a, b = r["simultaneous_95_ms"]
            return f"{r['saving_ms']:+.1f} ({a:+.1f} to {b:+.1f})"

        for m, d in report["paired"][case].items():
            eligible = "yes" if d["eligible"] else "no"
            close = "yes" if d["cpu_close"] else "no"
            repeat = recheck["pairs"][case][m]["cpu_ratios"]
            lines.append(
                f"{m} | {interval(d)} | {interval(d['tight'])} | {d['cpu_ratio']:.3f} | {eligible} | {close} | {min(repeat):.3f}–{max(repeat):.3f}"
            )
        lines.extend(
            [
                "",
                "### Stop diagnostics",
                "",
                (
                    "Missed epochs count failures to confirm. Stop coverage uses only epochs in which "
                    "the width-only rule fired. Coverage at stop refers to the triggering frame. Pair coverage requires both qualifying frames to cover truth. The post-step column covers the first four frames after the change."
                ),
                "",
                "Method | Post-step cover | Missed ±0.22 | Stops ±0.22 | Cover at stop | Pair cover | Missed ±0.10 | Stops ±0.10 | Cover at stop | Pair cover",
                ":--|--:|--:|--:|--:|--:|--:|--:|--:|--:",
            ]
        )

        def stops(a, obs):
            c = a["coverage_at_width_stop"]
            label = "—" if c is None else f"{c:.2%}"
            both = "—" if not obs["stops"] else f"{obs['both_covered'] / obs['stops']:.2%}"
            return f"{a['unconfirmed']} | {a['width_stops']} | {label} | {both}"

        for m, a in rows.items():
            obs = recheck["rows"][case][m]
            lines.append(
                f"{m} | {a['coverage_after_step']:.2%} | {stops(a, obs['primary'])} | {stops(a['tight'], obs['tight'])}"
            )
        lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    (ROOT.parent / "docs" / "tables.md").write_text(
        render(
            json.loads((ROOT / "results.json").read_text()),
            json.loads((ROOT / "recheck.json").read_text()),
        )
    )
