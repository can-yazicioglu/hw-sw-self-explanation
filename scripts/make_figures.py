"""Figures, drawn from our own data. Output is deterministic text (SVG, DOT).

python scripts/make_figures.py    write figures/
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from selfx import explicit  # noqa: E402
from selfx.cases import uart  # noqa: E402

CELL_W, CELL_H, LABEL_W, PAD = 118, 30, 190, 12
FONT = "font-family='Helvetica,Arial,sans-serif' font-size='13'"


def timeline_svg(key: str) -> str:
    """What the driver expects and what the device does, step by step."""
    scenario = uart.BY_KEY[key]
    inst = uart.instance(scenario)
    k = scenario.bound
    run = explicit.layered(inst, k, without=["C.target"])
    dev = inst.machine("E")
    pos = {name: dev.inputs.position(name) for name in dev.inputs.names}
    rows = [
        ("driver action", [run.inputs["A"][t][0] for t in range(k)]),
        ("transmitter enabled", [run.inputs["E"][t][pos["txen"]] for t in range(k)]),
        ("baud clock running", [run.inputs["E"][t][pos["baud"]] for t in range(k)]),
        ("flow control on", [run.inputs["E"][t][pos["ctsen"]] for t in range(k)]),
        ("CTS asserted", [run.inputs["E"][t][pos["cts"]] for t in range(k)]),
        ("device state after step", [run.states["E"][t + 1] for t in range(k)]),
        ("device detail", [run.outputs["E"][t][1] for t in range(k)]),
        ("device status", [run.outputs["E"][t][0] for t in range(k)]),
        ("driver expects", [run.outputs["A"][t][0] for t in range(k)]),
    ]
    width = LABEL_W + k * CELL_W + 2 * PAD
    height = (len(rows) + 1) * CELL_H + 2 * PAD + 24
    out = [
        f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' "
        f"viewBox='0 0 {width} {height}' role='img' "
        f"aria-label='UART scenario {key}: driver expectation and device behaviour per step'>",
        f"<rect width='{width}' height='{height}' fill='#ffffff'/>",
        f"<text x='{PAD}' y='{PAD + 14}' {FONT} font-weight='bold' fill='#1a1a1a'>"
        f"Scenario {key}: {scenario.title}</text>",
    ]
    top = PAD + 24
    for t in range(k):
        x = LABEL_W + PAD + t * CELL_W
        out.append(
            f"<text x='{x + CELL_W / 2:.0f}' y='{top + 20}' {FONT} text-anchor='middle' "
            f"fill='#444444'>step {t}</text>"
        )
    for r, (label, values) in enumerate(rows):
        y = top + (r + 1) * CELL_H
        out.append(f"<text x='{PAD}' y='{y + 20}' {FONT} fill='#1a1a1a'>{label}</text>")
        for t, value in enumerate(values):
            x = LABEL_W + PAD + t * CELL_W
            last = t == k - 1 and label in ("device status", "driver expects")
            fill = "#fde2e2" if last else "#f3f5f7"
            stroke = "#b42318" if last else "#c5ccd3"
            out.append(
                f"<rect x='{x}' y='{y}' width='{CELL_W - 4}' height='{CELL_H - 4}' rx='4' "
                f"fill='{fill}' stroke='{stroke}'/>"
            )
            out.append(
                f"<text x='{x + (CELL_W - 4) / 2:.0f}' y='{y + 18}' {FONT} text-anchor='middle' "
                f"fill='#1a1a1a'>{value}</text>"
            )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def figure_files() -> dict[str, str]:
    files = {f"uart_{key}.svg": timeline_svg(key) for key in ("burst_blocked", "late_enable")}
    files["uart_driver_view.dot"] = uart.driver_view().to_dot()
    return files


if __name__ == "__main__":
    target = ROOT / "figures"
    target.mkdir(exist_ok=True)
    for name, text in figure_files().items():
        (target / name).write_text(text, encoding="utf-8")
        print(f"wrote figures/{name}")
