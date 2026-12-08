import os
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

CSV_PATH = sys.argv[1] if len(sys.argv) > 1 else "results_20261201_151321/summary_results.csv"
OUT_DIR = "plots_output"
os.makedirs(OUT_DIR, exist_ok=True)

df = pd.read_csv(CSV_PATH)
df["little_avg_ms"] = (df["concurrency"] / df["throughput_rps"]) * 1000.0
df["cpu_eff_rps_per_core"] = df["throughput_rps"] / df["avg_cpu_cores"]

stats = (
    df.groupby(["lang", "concurrency"], as_index=False)
    .agg(
        rps_med=("throughput_rps", "median"),
        rps_q25=("throughput_rps", lambda x: np.percentile(x, 25)),
        rps_q75=("throughput_rps", lambda x: np.percentile(x, 75)),
        little_med=("little_avg_ms", "median"),
        p99_med=("p99_ms", "median"),
        rss_med=("peak_rss_mb", "median"),
        cpu_eff_med=("cpu_eff_rps_per_core", "median"),
    )
    .sort_values(["lang", "concurrency"])
)

sns.set_theme(style="whitegrid", context="paper", font_scale=1.15)
plt.rcParams.update({"font.family": "serif", "axes.edgecolor": "#333333", "axes.linewidth": 0.8})

PALETTE = {"Rust": "#D95F02", "Go": "#1B9E77", "Java": "#7570B3"}
MARKERS = {"Rust": "o", "Go": "s", "Java": "^"}
ORDER = ["Rust", "Go", "Java"]
CONCURRENCIES = sorted(df["concurrency"].unique())
x = np.arange(len(CONCURRENCIES))
width = 0.25

# 1. Throughput Scaling
fig, ax = plt.subplots(figsize=(5.6, 4.0))
for lang in ORDER:
    sub = stats[stats["lang"] == lang]
    ax.plot(sub["concurrency"], sub["rps_med"], marker=MARKERS[lang], markersize=6.5, linewidth=2.0, label=lang, color=PALETTE[lang])
    ax.fill_between(sub["concurrency"], sub["rps_q25"], sub["rps_q75"], alpha=0.18, color=PALETTE[lang])
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xticks(CONCURRENCIES)
ax.set_xticklabels([str(c) for c in CONCURRENCIES])
ax.set_title("Throughput Scaling (Median & IQR)", fontweight="bold")
ax.set_xlabel("Concurrency (Simultaneous Connections)")
ax.set_ylabel("Throughput (Requests / sec) [Log]")
ax.legend(title="Runtime", frameon=True)
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "fig_throughput.pdf"), bbox_inches="tight")
plt.close()

# 2. Tail Latency (p99) vs Derived Mean (W)
fig, ax = plt.subplots(figsize=(5.6, 4.0))
for lang in ORDER:
    sub = stats[stats["lang"] == lang]
    ax.plot(sub["concurrency"], sub["p99_med"], marker="s", markersize=6, linewidth=2.0, label=f"{lang} ($p_{{99}}$)", color=PALETTE[lang])
    ax.plot(sub["concurrency"], sub["little_med"], marker="o", markersize=5, linestyle="--", linewidth=1.5, alpha=0.85, label=f"{lang} (Mean $W$)", color=PALETTE[lang])
ax.axhline(20, color="#555555", linestyle=":", linewidth=1.2, label="Downstream I/O (20 ms)")
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xticks(CONCURRENCIES)
ax.set_xticklabels([str(c) for c in CONCURRENCIES])
ax.set_title("Tail Latency ($p_{99}$) vs. Derived Mean ($W$)", fontweight="bold")
ax.set_xlabel("Concurrency (Simultaneous Connections)")
ax.set_ylabel("Latency (ms) [Log]")
ax.legend(fontsize=8.2, ncol=2, frameon=True)
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "fig_latency.pdf"), bbox_inches="tight")
plt.close()

# 3. Peak RSS Memory Footprint
fig, ax = plt.subplots(figsize=(5.6, 4.0))
for i, lang in enumerate(ORDER):
    sub = stats[stats["lang"] == lang]
    bars = ax.bar(x + (i - 1) * width, sub["rss_med"], width, label=lang, color=PALETTE[lang], edgecolor="black", linewidth=0.6)
    for bar, val in zip(bars, sub["rss_med"]):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 15, f"{val:.0f}", ha="center", va="bottom", fontsize=8)
ax.set_xticks(x)
ax.set_xticklabels([str(c) for c in CONCURRENCIES])
ax.set_ylim(0, max(stats["rss_med"]) * 1.15)
ax.set_title("Peak Memory Footprint (Median Peak RSS)", fontweight="bold")
ax.set_xlabel("Concurrency (Simultaneous Connections)")
ax.set_ylabel("Peak RSS Memory (MB)")
ax.legend(title="Runtime", frameon=True)
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "fig_memory_rss.pdf"), bbox_inches="tight")
plt.close()

# 4. Normalized CPU Efficiency
fig, ax = plt.subplots(figsize=(5.6, 4.0))
for i, lang in enumerate(ORDER):
    sub = stats[stats["lang"] == lang]
    bars = ax.bar(x + (i - 1) * width, sub["cpu_eff_med"], width, label=lang, color=PALETTE[lang], edgecolor="black", linewidth=0.6)
    for bar, val in zip(bars, sub["cpu_eff_med"]):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 180, f"{val:.0f}", ha="center", va="bottom", fontsize=8)
ax.set_xticks(x)
ax.set_xticklabels([str(c) for c in CONCURRENCIES])
ax.set_ylim(0, max(stats["cpu_eff_med"]) * 1.15)
ax.set_title("CPU Efficiency (Throughput per Active Core)", fontweight="bold")
ax.set_xlabel("Concurrency (Simultaneous Connections)")
ax.set_ylabel("Efficiency (RPS / CPU Core)")
ax.legend(title="Runtime", frameon=True)
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "fig_cpu_efficiency.pdf"), bbox_inches="tight")
plt.close()

print(f"Saved 4 standalone PDF figures to '{OUT_DIR}/'")