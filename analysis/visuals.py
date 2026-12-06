from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation, PillowWriter

from .pipeline import CORE_METRICS, TARGET_MACHINE_ID


def _style_dark_axes(fig, ax, title: str, xlabel: str, ylabel: str) -> None:
    fig.patch.set_facecolor("#0f141c")
    ax.set_facecolor("#161d28")
    ax.tick_params(colors="#dbe4f0", labelsize=9)
    ax.xaxis.label.set_color("#e6edf3")
    ax.yaxis.label.set_color("#e6edf3")
    ax.title.set_color("#f8fafc")
    ax.set_title(title, fontsize=11.5, fontweight="bold", pad=12)
    ax.set_xlabel(xlabel, fontsize=9.5, labelpad=8)
    ax.set_ylabel(ylabel, fontsize=9.5, labelpad=8)
    ax.grid(True, linestyle="--", alpha=0.2, color="#94a3b8")
    for spine in ax.spines.values():
        spine.set_color("#2d3a4f")


def _build_plotly_html(
    fig_title: str,
    x_values: list,
    y_series: dict[str, list[float]],
    x_label: str,
    y_label: str,
    frame_prefix: str,
) -> str:
    """Generates a lightweight, self-contained HTML animation with Play/Pause and slider controls."""
    import json

    series_names = list(y_series.keys())
    n_frames = len(x_values)
    max_frames = min(n_frames, 45)
    step = max(1, n_frames // max_frames)
    indices = list(range(step, n_frames + 1, step))
    if indices and indices[-1] != n_frames:
        indices.append(n_frames)
    if not indices:
        indices = [n_frames]

    frames_payload = []
    for idx in indices:
        x_slice = x_values[:idx]
        traces_slice = {}
        for name in series_names:
            traces_slice[name] = y_series[name][:idx]
        frames_payload.append(
            {
                "label": f"{frame_prefix} {idx}/{n_frames}",
                "x": x_slice,
                "series": traces_slice,
            }
        )

    palette = ["#ef4444", "#f59e0b", "#38bdf8", "#34d399"]
    initial_traces = []
    for i, name in enumerate(series_names):
        color = palette[i % len(palette)]
        initial_traces.append(
            {
                "type": "scatter",
                "mode": "lines+markers",
                "name": name,
                "x": frames_payload[0]["x"],
                "y": frames_payload[0]["series"][name],
                "line": {"color": color, "width": 2.4},
                "marker": {"color": color, "size": 5},
            }
        )

    all_y = [val for vals in y_series.values() for val in vals if np.isfinite(val)]
    y_min = float(min(all_y)) if all_y else 0.0
    y_max = float(max(all_y)) if all_y else 1.0
    pad = max((y_max - y_min) * 0.08, 0.5)

    data_json = json.dumps(initial_traces)
    frames_json = json.dumps(frames_payload)
    layout_json = json.dumps(
        {
            "paper_bgcolor": "#0f141c",
            "plot_bgcolor": "#161d28",
            "font": {"color": "#e6edf3", "family": "Segoe UI, Arial, sans-serif"},
            "title": {"text": fig_title, "font": {"size": 15, "color": "#f8fafc"}},
            "xaxis": {
                "title": x_label,
                "gridcolor": "rgba(148, 163, 184, 0.16)",
                "zerolinecolor": "rgba(148, 163, 184, 0.25)",
            },
            "yaxis": {
                "title": y_label,
                "range": [y_min - pad, y_max + pad],
                "gridcolor": "rgba(148, 163, 184, 0.16)",
                "zerolinecolor": "rgba(148, 163, 184, 0.25)",
            },
            "legend": {"orientation": "h", "y": -0.2},
            "margin": {"t": 50, "r": 24, "b": 70, "l": 58},
        }
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{fig_title}</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body {{
      margin: 0;
      padding: 12px;
      background: #0f141c;
      color: #e6edf3;
      font-family: "Segoe UI", system-ui, sans-serif;
    }}
    .anim-bar {{
      display: flex;
      align-items: center;
      gap: 10px;
      margin-bottom: 10px;
      flex-wrap: wrap;
    }}
    .anim-btn {{
      background: #dc2626;
      color: #ffffff;
      border: none;
      border-radius: 6px;
      padding: 6px 14px;
      font-size: 13px;
      font-weight: 600;
      cursor: pointer;
    }}
    .anim-btn.secondary {{
      background: #243044;
      color: #e6edf3;
    }}
    .anim-btn:hover {{
      opacity: 0.9;
    }}
    #frameSlider {{
      flex: 1;
      min-width: 140px;
      accent-color: #ef4444;
    }}
    .frame-label {{
      font-size: 12.5px;
      color: #9fb0c7;
      min-width: 115px;
      text-align: right;
    }}
    #chart {{
      width: 100%;
      height: 360px;
    }}
  </style>
</head>
<body>
  <div class="anim-bar">
    <button id="playPauseBtn" class="anim-btn" type="button">Pause</button>
    <button id="resetBtn" class="anim-btn secondary" type="button">Reset</button>
    <input id="frameSlider" type="range" min="0" max="{len(frames_payload) - 1}" value="0" />
    <span id="frameReadout" class="frame-label">{frames_payload[0]["label"]}</span>
  </div>
  <div id="chart"></div>

  <script>
    const traces = {data_json};
    const frames = {frames_json};
    const layout = {layout_json};

    Plotly.newPlot("chart", traces, layout, {{responsive: true, displaylogo: false}});

    let currentIdx = 0;
    let playing = true;
    let timer = null;

    const slider = document.getElementById("frameSlider");
    const readout = document.getElementById("frameReadout");
    const playPauseBtn = document.getElementById("playPauseBtn");
    const resetBtn = document.getElementById("resetBtn");

    function renderFrame(idx) {{
      currentIdx = Math.max(0, Math.min(idx, frames.length - 1));
      const f = frames[currentIdx];
      const names = Object.keys(f.series);
      const xArr = names.map(() => f.x);
      const yArr = names.map((n) => f.series[n]);
      Plotly.update("chart", {{ x: xArr, y: yArr }}, {{}}, names.map((_, i) => i));
      slider.value = String(currentIdx);
      readout.textContent = f.label;
    }}

    function startLoop() {{
      stopLoop();
      playing = true;
      playPauseBtn.textContent = "Pause";
      timer = setInterval(() => {{
        const nextIdx = (currentIdx + 1) % frames.length;
        renderFrame(nextIdx);
      }}, 260);
    }}

    function stopLoop() {{
      playing = false;
      playPauseBtn.textContent = "Play";
      if (timer) {{
        clearInterval(timer);
        timer = null;
      }}
    }}

    playPauseBtn.addEventListener("click", () => {{
      if (playing) {{
        stopLoop();
      }} else {{
        startLoop();
      }}
    }});

    resetBtn.addEventListener("click", () => {{
      stopLoop();
      renderFrame(0);
    }});

    slider.addEventListener("input", (e) => {{
      stopLoop();
      renderFrame(parseInt(e.target.value, 10));
    }});

    startLoop();
  </script>
</body>
</html>"""


def generate_visuals(
    df_clean: pd.DataFrame,
    summary_rows: list[dict],
    outputs_static_dir: Path,
    outputs_anim_dir: Path,
    public_plots_dir: Path | None = None,
    public_anim_dir: Path | None = None,
) -> dict:
    outputs_static_dir.mkdir(parents=True, exist_ok=True)
    outputs_anim_dir.mkdir(parents=True, exist_ok=True)
    if public_plots_dir is not None:
        public_plots_dir.mkdir(parents=True, exist_ok=True)
    if public_anim_dir is not None:
        public_anim_dir.mkdir(parents=True, exist_ok=True)

    # 1. Static Graph 1: Boxplot of Temperature_C across Operation_Mode
    fig1, ax1 = plt.subplots(figsize=(7.5, 4.4), dpi=150)
    modes = sorted(df_clean["Operation_Mode"].unique())
    box_data = [df_clean[df_clean["Operation_Mode"] == m]["Temperature_C"].to_numpy() for m in modes]
    bp = ax1.boxplot(
        box_data,
        tick_labels=modes,
        patch_artist=True,
        medianprops={"color": "#fef08a", "linewidth": 2},
        whiskerprops={"color": "#cbd5e1"},
        capprops={"color": "#cbd5e1"},
        flierprops={"marker": "o", "markerfacecolor": "#ef4444", "markersize": 5, "alpha": 0.85},
    )
    box_colors = ["#ef4444", "#f59e0b", "#38bdf8", "#a855f7"]
    for patch, color in zip(bp["boxes"], box_colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.55)
        patch.set_edgecolor("#f8fafc")
    _style_dark_axes(
        fig1,
        ax1,
        f"IND-04 ({TARGET_MACHINE_ID}): Temperature Distribution by Operation Mode",
        "Operation Mode",
        "Temperature (°C)",
    )
    fig1.tight_layout()
    boxplot_path = outputs_static_dir / "ind04_boxplot.png"
    fig1.savefig(boxplot_path)
    plt.close(fig1)

    # 2. Static Graph 2: Flagged IQR Outliers per Metric
    fig2, ax2 = plt.subplots(figsize=(7.5, 4.4), dpi=150)
    summary_df = pd.DataFrame(summary_rows)
    outlier_by_metric = (
        summary_df.groupby("metric", as_index=False)["outliers"]
        .sum()
        .sort_values("outliers", ascending=True)
    )
    bars = ax2.barh(
        outlier_by_metric["metric"],
        outlier_by_metric["outliers"],
        color="#ef4444",
        alpha=0.82,
        edgecolor="#fecaca",
    )
    for bar in bars:
        w = bar.get_width()
        ax2.text(
            w + 0.3,
            bar.get_y() + bar.get_height() / 2,
            f"{int(w)}",
            va="center",
            ha="left",
            color="#f8fafc",
            fontsize=8.5,
            fontweight="bold",
        )
    _style_dark_axes(
        fig2,
        ax2,
        f"IND-04 ({TARGET_MACHINE_ID}): Flagged 1.5×IQR Outliers by Process Metric",
        "Flagged Outlier Count (across Operation Modes)",
        "Process Variable",
    )
    fig2.tight_layout()
    outliers_path = outputs_static_dir / "ind04_outlier_counts.png"
    fig2.savefig(outliers_path)
    plt.close(fig2)

    # 3. Static Graph 3: Correlation Heatmap across Core Metrics
    fig3, ax3 = plt.subplots(figsize=(7.2, 5.2), dpi=150)
    corr_matrix = df_clean[CORE_METRICS].corr(method="pearson").to_numpy()
    im = ax3.imshow(corr_matrix, cmap="coolwarm", vmin=-1, vmax=1)
    short_labels = ["Temp", "Vib", "Press", "Energy", "RPM", "Thruput"]
    ax3.set_xticks(range(len(short_labels)))
    ax3.set_yticks(range(len(short_labels)))
    ax3.set_xticklabels(short_labels, rotation=25, ha="right", color="#e6edf3", fontsize=9)
    ax3.set_yticklabels(short_labels, color="#e6edf3", fontsize=9)
    for r in range(len(short_labels)):
        for c in range(len(short_labels)):
            val = corr_matrix[r, c]
            txt_color = "#0f172a" if abs(val) < 0.55 else "#ffffff"
            ax3.text(c, r, f"{val:.2f}", ha="center", va="center", color=txt_color, fontsize=8.5, fontweight="bold")
    cbar = fig3.colorbar(im, ax=ax3, fraction=0.046, pad=0.04)
    cbar.ax.yaxis.set_tick_params(color="#dbe4f0", labelsize=8.5)
    plt.setp(plt.getp(cbar.ax.axes, "yticklabels"), color="#dbe4f0")
    cbar.set_label("Pearson r", color="#e6edf3", fontsize=9)
    _style_dark_axes(
        fig3,
        ax3,
        f"IND-04 ({TARGET_MACHINE_ID}): Process Variable Correlation Matrix",
        "Process Metric",
        "Process Metric",
    )
    ax3.grid(False)
    fig3.tight_layout()
    heatmap_path = outputs_static_dir / "ind04_correlation_heatmap.png"
    fig3.savefig(heatmap_path)
    plt.close(fig3)

    # Mirror static plots into static/plots/ so Flask templates can render them directly
    if public_plots_dir is not None:
        for src in (boxplot_path, outliers_path, heatmap_path):
            (public_plots_dir / src.name).write_bytes(src.read_bytes())

    # 4. Animation 1: Cumulative Observation Progression (Temperature & Vibration)
    obs_indices = list(range(1, len(df_clean) + 1))
    anim1_html = _build_plotly_html(
        fig_title=f"IND-04 ({TARGET_MACHINE_ID}): Cumulative Telemetry Progression",
        x_values=obs_indices,
        y_series={
            "Temperature_C (°C)": [round(float(x), 2) for x in df_clean["Temperature_C"].tolist()],
            "Vibration_mm_s (mm/s)": [round(float(x), 3) for x in df_clean["Vibration_mm_s"].tolist()],
        },
        x_label="Observation Index (Filtered Subset Sequence)",
        y_label="Measured Sensor Value",
        frame_prefix="Sample",
    )
    anim1_path = outputs_anim_dir / "ind04_telemetry_progression.html"
    anim1_path.write_text(anim1_html, encoding="utf-8")

    # 5. Animation 2: Mode-by-Mode Mean Metric Comparison Progression
    mode_means = (
        df_clean.groupby("Operation_Mode", sort=True)[
            ["Temperature_C", "Energy_Consumption_kWh", "Throughput_units_hr"]
        ]
        .mean()
        .reset_index()
    )
    anim2_html = _build_plotly_html(
        fig_title=f"IND-04 ({TARGET_MACHINE_ID}): Mean Process Profile Across Operation Modes",
        x_values=mode_means["Operation_Mode"].tolist(),
        y_series={
            "Mean Temperature_C (°C)": [round(float(x), 2) for x in mode_means["Temperature_C"].tolist()],
            "Mean Energy_Consumption_kWh (kWh)": [
                round(float(x), 2) for x in mode_means["Energy_Consumption_kWh"].tolist()
            ],
            "Mean Throughput_units_hr (units/hr)": [
                round(float(x), 2) for x in mode_means["Throughput_units_hr"].tolist()
            ],
        },
        x_label="Operation Mode",
        y_label="Group Mean Value",
        frame_prefix="Mode Step",
    )
    anim2_path = outputs_anim_dir / "ind04_mode_comparison_frames.html"
    anim2_path.write_text(anim2_html, encoding="utf-8")

    # Optional GIF export for quick previewing
    gif_path = outputs_anim_dir / "ind04_convergence.gif"
    fig_gif, ax_gif = plt.subplots(figsize=(6.8, 3.8), dpi=120)
    temps = df_clean["Temperature_C"].to_numpy(dtype=float)
    steps = np.arange(1, len(temps) + 1)
    running_mean = np.cumsum(temps) / steps

    def _update_gif(frame_i: int):
        ax_gif.clear()
        end_i = min(len(steps), max(5, (frame_i + 1) * max(1, len(steps) // 25)))
        ax_gif.plot(steps[:end_i], temps[:end_i], color="#38bdf8", linewidth=1.3, alpha=0.75, label="Temp (°C)")
        ax_gif.plot(
            steps[:end_i],
            running_mean[:end_i],
            color="#ef4444",
            linewidth=2.2,
            label="Cumulative Mean (°C)",
        )
        _style_dark_axes(
            fig_gif,
            ax_gif,
            f"IND-04 ({TARGET_MACHINE_ID}): Running Mean Convergence",
            "Observation Index",
            "Temperature (°C)",
        )
        ax_gif.legend(loc="upper right", facecolor="#161d28", edgecolor="#2d3a4f", labelcolor="#e6edf3", fontsize=8)

    anim_obj = FuncAnimation(fig_gif, _update_gif, frames=25, interval=140)
    anim_obj.save(gif_path, writer=PillowWriter(fps=8))
    plt.close(fig_gif)

    if public_anim_dir is not None:
        for src in (anim1_path, anim2_path, gif_path):
            (public_anim_dir / src.name).write_bytes(src.read_bytes())

    return {
        "boxplot": "plots/ind04_boxplot.png",
        "outlier_counts": "plots/ind04_outlier_counts.png",
        "correlation_heatmap": "plots/ind04_correlation_heatmap.png",
        "anim_telemetry": "animations/ind04_telemetry_progression.html",
        "anim_modes": "animations/ind04_mode_comparison_frames.html",
        "anim_gif": "animations/ind04_convergence.gif",
    }