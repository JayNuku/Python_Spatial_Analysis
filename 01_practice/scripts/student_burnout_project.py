import os
from pathlib import Path


PROJECT_CACHE_DIR = Path(".cache")
MPL_CACHE_DIR = Path(".matplotlib_cache")
PROJECT_CACHE_DIR.mkdir(exist_ok=True)
MPL_CACHE_DIR.mkdir(exist_ok=True)
os.environ.setdefault("XDG_CACHE_HOME", str(PROJECT_CACHE_DIR.resolve()))
os.environ.setdefault("MPLCONFIGDIR", str(MPL_CACHE_DIR.resolve()))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
DATA_FILE = WORKSPACE_ROOT / "03_data_library" / "csv" / "student_mental_health_burnout.csv"
OUTPUT_DIR = WORKSPACE_ROOT / "05_archived" / "old_outputs" / "student_burnout_project"
SUMMARY_FILE = OUTPUT_DIR / "summary_report.txt"


def load_data(path: Path) -> pd.DataFrame:
    """Load the dataset and fail early if the file is missing."""
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")
    return pd.read_csv(path)


def save_summary(df: pd.DataFrame) -> None:
    """Write a text report with beginner-friendly project findings."""
    numeric_columns = [
        "daily_study_hours",
        "daily_sleep_hours",
        "screen_time_hours",
        "anxiety_score",
        "depression_score",
        "academic_pressure_score",
        "financial_stress_score",
        "social_support_score",
        "physical_activity_hours",
        "attendance_percentage",
        "cgpa",
    ]

    burnout_counts = df["burnout_level"].value_counts().sort_index()
    means_by_burnout = (
        df.groupby("burnout_level")[numeric_columns].mean().round(2).sort_index()
    )
    burnout_code = df["burnout_level"].map({"Low": 1, "Medium": 2, "High": 3})
    burnout_correlations = (
        df[numeric_columns].assign(burnout_code=burnout_code).corr(numeric_only=True)[
            "burnout_code"
        ]
        .drop("burnout_code")
        .sort_values(key=lambda s: s.abs(), ascending=False)
        .round(3)
    )

    report_lines = [
        "Student Mental Health Burnout Project",
        "=" * 38,
        "",
        "1. Dataset Overview",
        f"- Rows: {len(df):,}",
        f"- Columns: {df.shape[1]}",
        f"- Missing values: {int(df.isna().sum().sum()):,}",
        "",
        "2. Burnout Distribution",
        burnout_counts.to_string(),
        "",
        "3. Average Numeric Values By Burnout Level",
        means_by_burnout.to_string(),
        "",
        "4. Correlation With Burnout Code (Low=1, Medium=2, High=3)",
        burnout_correlations.to_string(),
        "",
        "5. Learning Notes",
        "- The dataset is clean, so there was almost no data-wrangling needed.",
        "- Burnout classes are nearly perfectly balanced, which is unusual in real life.",
        "- Most numeric averages are nearly identical across burnout groups.",
        "- That suggests this dataset may be synthetic or randomly generated.",
        "- This is still useful: good analytics also means checking whether the data supports the story you expect.",
        "",
        "6. Suggested Next Steps",
        "- Practice filtering the data by gender, course, or year.",
        "- Try creating your own questions before making charts.",
        "- Build a simple dashboard later with Streamlit once you are comfortable with pandas.",
    ]

    SUMMARY_FILE.write_text("\n".join(report_lines), encoding="utf-8")


def create_visuals(df: pd.DataFrame) -> None:
    """Create a few charts that match a beginner EDA workflow."""
    sns.set_theme(style="whitegrid")

    plt.figure(figsize=(8, 5))
    sns.countplot(
        data=df,
        x="burnout_level",
        hue="burnout_level",
        order=["Low", "Medium", "High"],
        hue_order=["Low", "Medium", "High"],
        palette="Set2",
        legend=False,
    )
    plt.title("Burnout Level Distribution")
    plt.xlabel("Burnout Level")
    plt.ylabel("Student Count")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "burnout_distribution.png", dpi=200)
    plt.close()

    plt.figure(figsize=(8, 5))
    gender_by_burnout = pd.crosstab(df["gender"], df["burnout_level"])
    gender_by_burnout = gender_by_burnout[["Low", "Medium", "High"]]
    gender_by_burnout.plot(kind="bar", figsize=(8, 5), colormap="Set3")
    plt.title("Burnout Level By Gender")
    plt.xlabel("Gender")
    plt.ylabel("Student Count")
    plt.xticks(rotation=0)
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "burnout_by_gender.png", dpi=200)
    plt.close()

    mean_columns = [
        "daily_study_hours",
        "daily_sleep_hours",
        "screen_time_hours",
        "anxiety_score",
        "depression_score",
        "attendance_percentage",
        "cgpa",
    ]
    mean_by_burnout = (
        df.groupby("burnout_level")[mean_columns].mean().reindex(["Low", "Medium", "High"])
    )
    mean_by_burnout.T.plot(kind="bar", figsize=(12, 6))
    plt.title("Average Student Metrics By Burnout Level")
    plt.xlabel("Metric")
    plt.ylabel("Average Value")
    plt.xticks(rotation=45, ha="right")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "average_metrics_by_burnout.png", dpi=200)
    plt.close()

    numeric_df = df.select_dtypes(include="number")
    plt.figure(figsize=(10, 8))
    sns.heatmap(numeric_df.corr(), cmap="coolwarm", center=0)
    plt.title("Correlation Heatmap For Numeric Features")
    plt.tight_layout()
    plt.savefig(OUTPUT_DIR / "correlation_heatmap.png", dpi=200)
    plt.close()


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    df = load_data(DATA_FILE)
    save_summary(df)
    create_visuals(df)
    print("Project analysis complete.")
    print(f"Summary report: {SUMMARY_FILE}")
    print(f"Charts saved in: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
