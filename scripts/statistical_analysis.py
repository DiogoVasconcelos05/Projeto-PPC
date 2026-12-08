
import os
import sys
import numpy as np
import pandas as pd
from scipy.stats import kruskal
import scikit_posthocs as sp

# --------------------------------------------------
# Configuration
# --------------------------------------------------

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)

CSV_PATH = (
    sys.argv[1]
    if len(sys.argv) > 1
    else os.path.join(
        PROJECT_DIR,
        "results_20261201_151321",
        "summary_results.csv"
    )
)

OUT_DIR = os.path.join(PROJECT_DIR, "statistical_output")
os.makedirs(OUT_DIR, exist_ok=True)

LANGUAGES = ["Rust", "Go", "Java"]
CONCURRENCIES = [10, 100, 1000]

METRICS = [
    "throughput_rps",
    "p95_ms",
    "p99_ms",
    "avg_rss_mb",
    "peak_rss_mb",
    "avg_cpu_cores",
    "peak_cpu_cores",
]

ALPHA = 0.05
EXPECTED_RUNS = 10

# --------------------------------------------------
# Load data
# --------------------------------------------------

if not os.path.isfile(CSV_PATH):
    raise FileNotFoundError(
        f"Input CSV not found: {CSV_PATH}"
    )

df = pd.read_csv(CSV_PATH)

print(f"Loaded {len(df)} benchmark runs from '{CSV_PATH}'")

# --------------------------------------------------
# Validate data
# --------------------------------------------------

required_columns = [
    "lang",
    "concurrency",
    "run",
    *METRICS,
]

missing_columns = set(required_columns) - set(df.columns)

if missing_columns:
    raise ValueError(
        f"Missing columns: {sorted(missing_columns)}"
    )

# Convert metric columns to numeric values
for metric in METRICS:
    df[metric] = pd.to_numeric(
        df[metric], errors="coerce"
    )

    if df[metric].isna().any():
        raise ValueError(
            f"Missing or invalid values detected in '{metric}'."
        )

# Validate language and concurrency values
if set(df["lang"].unique()) != set(LANGUAGES):
    raise ValueError(
        f"Unexpected languages: {sorted(df['lang'].unique())}"
    )

if set(df["concurrency"].unique()) != set(CONCURRENCIES):
    raise ValueError(
        f"Unexpected concurrency levels: "
        f"{sorted(df['concurrency'].unique())}"
    )

# Validate total number of runs
expected_total = (
    len(LANGUAGES)
    * len(CONCURRENCIES)
    * EXPECTED_RUNS
)

if len(df) != expected_total:
    raise ValueError(
        f"Expected {expected_total} runs, found {len(df)}."
    )

# Check for duplicated experimental runs
if df.duplicated(
    ["lang", "concurrency", "run"]
).any():
    raise ValueError(
        "Duplicate experimental runs detected."
    )

# Check number of runs per language and concurrency
for concurrency in CONCURRENCIES:
    for lang in LANGUAGES:

        count = len(
            df[
                (df["concurrency"] == concurrency)
                & (df["lang"] == lang)
            ]
        )

        if count != EXPECTED_RUNS:
            raise ValueError(
                f"Expected {EXPECTED_RUNS} runs for "
                f"{lang}, C={concurrency}; found {count}."
            )

print("Data validation passed.")

# --------------------------------------------------
# Statistical analysis
# --------------------------------------------------

descriptive_results = []
inferential_results = []
posthoc_results = []

for metric in METRICS:
    for concurrency in CONCURRENCIES:

        subset = df[
            df["concurrency"] == concurrency
        ]

        groups = {
            lang: subset.loc[
                subset["lang"] == lang, metric
            ].to_numpy()
            for lang in LANGUAGES
        }

        # ------------------------------------------
        # Descriptive statistics
        # ------------------------------------------

        for lang, values in groups.items():

            q25 = np.percentile(values, 25)
            q75 = np.percentile(values, 75)

            descriptive_results.append({
                "metric": metric,
                "concurrency": concurrency,
                "lang": lang,
                "n": len(values),
                "median": np.median(values),
                "q25": q25,
                "q75": q75,
                "iqr": q75 - q25,
            })

        # ------------------------------------------
        # Kruskal-Wallis omnibus test
        # ------------------------------------------

        h_stat, p_value = kruskal(
            *[groups[lang] for lang in LANGUAGES]
        )

        n = sum(
            len(values)
            for values in groups.values()
        )

        # Epsilon-squared convention used in the report
        epsilon_squared = h_stat / (n - 1)

        inferential_results.append({
            "metric": metric,
            "concurrency": concurrency,
            "H": h_stat,
            "df": len(LANGUAGES) - 1,
            "p_value": p_value,
            "epsilon_squared": epsilon_squared,
            "significant": p_value < ALPHA,
        })

        # ------------------------------------------
        # Dunn post-hoc test with Holm correction
        # ------------------------------------------

        if p_value < ALPHA:

            dunn_input = subset[
                ["lang", metric]
            ]

            dunn_matrix = sp.posthoc_dunn(
                dunn_input,
                val_col=metric,
                group_col="lang",
                p_adjust="holm",
            )

            for i, lang_a in enumerate(LANGUAGES):
                for lang_b in LANGUAGES[i + 1:]:

                    adjusted_p = dunn_matrix.loc[
                        lang_a, lang_b
                    ]

                    posthoc_results.append({
                        "metric": metric,
                        "concurrency": concurrency,
                        "comparison": f"{lang_a} vs {lang_b}",
                        "p_holm": adjusted_p,
                        "significant": adjusted_p < ALPHA,
                    })

# --------------------------------------------------
# Export results
# --------------------------------------------------

descriptive_path = os.path.join(
    OUT_DIR, "descriptive_statistics.csv"
)

kruskal_path = os.path.join(
    OUT_DIR, "kruskal_wallis_results.csv"
)

dunn_path = os.path.join(
    OUT_DIR, "dunn_holm_results.csv"
)

pd.DataFrame(descriptive_results).to_csv(
    descriptive_path, index=False
)

pd.DataFrame(inferential_results).to_csv(
    kruskal_path, index=False
)

pd.DataFrame(posthoc_results).to_csv(
    dunn_path, index=False
)

# --------------------------------------------------
# Summary
# --------------------------------------------------

print("\nAnalysis complete.")
print(f"Results saved to '{OUT_DIR}/':")
print("- descriptive_statistics.csv")
print("- kruskal_wallis_results.csv")
print("- dunn_holm_results.csv")

print(
    f"\nKruskal-Wallis significant results: "
    f"{sum(r['significant'] for r in inferential_results)}"
    f"/{len(inferential_results)}"
)
