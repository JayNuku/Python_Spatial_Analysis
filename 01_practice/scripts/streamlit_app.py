from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st


WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
DATA_FILE = WORKSPACE_ROOT / "03_data_library" / "csv" / "student_mental_health_burnout.csv"
NUMERIC_COLUMNS = [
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


@st.cache_data
def load_data() -> pd.DataFrame:
    return pd.read_csv(DATA_FILE)


def apply_filters(df: pd.DataFrame) -> pd.DataFrame:
    st.sidebar.header("Filters")

    genders = st.sidebar.multiselect(
        "Gender", sorted(df["gender"].unique()), default=sorted(df["gender"].unique())
    )
    courses = st.sidebar.multiselect(
        "Course", sorted(df["course"].unique()), default=sorted(df["course"].unique())
    )
    years = st.sidebar.multiselect(
        "Year", sorted(df["year"].unique()), default=sorted(df["year"].unique())
    )
    burnout_levels = st.sidebar.multiselect(
        "Burnout Level",
        ["Low", "Medium", "High"],
        default=["Low", "Medium", "High"],
    )

    filtered = df[
        df["gender"].isin(genders)
        & df["course"].isin(courses)
        & df["year"].isin(years)
        & df["burnout_level"].isin(burnout_levels)
    ]
    return filtered


def burnout_distribution_chart(df: pd.DataFrame) -> alt.Chart:
    chart_data = (
        df["burnout_level"]
        .value_counts()
        .reindex(["Low", "Medium", "High"])
        .fillna(0)
        .rename_axis("burnout_level")
        .reset_index(name="student_count")
    )

    return (
        alt.Chart(chart_data)
        .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6)
        .encode(
            x=alt.X("burnout_level:N", title="Burnout Level"),
            y=alt.Y("student_count:Q", title="Student Count"),
            color=alt.Color(
                "burnout_level:N",
                scale=alt.Scale(
                    domain=["Low", "Medium", "High"],
                    range=["#7cc6a6", "#f2c14e", "#e76f51"],
                ),
                legend=None,
            ),
            tooltip=["burnout_level", "student_count"],
        )
    )


def burnout_by_gender_chart(df: pd.DataFrame) -> alt.Chart:
    chart_data = (
        df.groupby(["gender", "burnout_level"])
        .size()
        .reset_index(name="student_count")
    )

    return (
        alt.Chart(chart_data)
        .mark_bar()
        .encode(
            x=alt.X("gender:N", title="Gender"),
            y=alt.Y("student_count:Q", title="Student Count"),
            color=alt.Color(
                "burnout_level:N",
                scale=alt.Scale(
                    domain=["Low", "Medium", "High"],
                    range=["#7cc6a6", "#f2c14e", "#e76f51"],
                ),
            ),
            tooltip=["gender", "burnout_level", "student_count"],
        )
    )


def averages_by_burnout(df: pd.DataFrame) -> pd.DataFrame:
    metrics = [
        "daily_study_hours",
        "daily_sleep_hours",
        "screen_time_hours",
        "anxiety_score",
        "depression_score",
        "attendance_percentage",
        "cgpa",
    ]
    summary = (
        df.groupby("burnout_level")[metrics]
        .mean()
        .reindex(["Low", "Medium", "High"])
        .round(2)
        .T.reset_index()
        .rename(columns={"index": "metric"})
    )
    return summary.melt(id_vars="metric", var_name="burnout_level", value_name="average")


def average_metrics_chart(df: pd.DataFrame) -> alt.Chart:
    chart_data = averages_by_burnout(df)
    return (
        alt.Chart(chart_data)
        .mark_bar()
        .encode(
            x=alt.X("metric:N", title="Metric", sort=None),
            y=alt.Y("average:Q", title="Average Value"),
            color=alt.Color(
                "burnout_level:N",
                scale=alt.Scale(
                    domain=["Low", "Medium", "High"],
                    range=["#7cc6a6", "#f2c14e", "#e76f51"],
                ),
            ),
            xOffset="burnout_level:N",
            tooltip=["metric", "burnout_level", "average"],
        )
    )


def correlation_table(df: pd.DataFrame) -> pd.DataFrame:
    burnout_code = df["burnout_level"].map({"Low": 1, "Medium": 2, "High": 3})
    correlations = (
        df[NUMERIC_COLUMNS]
        .assign(burnout_code=burnout_code)
        .corr(numeric_only=True)["burnout_code"]
        .drop("burnout_code")
        .sort_values(key=lambda s: s.abs(), ascending=False)
        .round(3)
        .reset_index()
    )
    correlations.columns = ["metric", "correlation_with_burnout"]
    return correlations


def main() -> None:
    st.set_page_config(
        page_title="Student Burnout Dashboard",
        page_icon="📊",
        layout="wide",
    )

    st.title("Student Burnout Analytics Dashboard")
    st.write(
        "Explore the student mental health burnout dataset, practice analytics thinking, "
        "and notice when the data looks too neat to be fully realistic."
    )

    df = load_data()
    filtered_df = apply_filters(df)

    if filtered_df.empty:
        st.warning("No rows match the current filters. Adjust the sidebar selections.")
        return

    rows_col, cols_col, missing_col, burnout_col = st.columns(4)
    rows_col.metric("Rows", f"{len(filtered_df):,}")
    cols_col.metric("Columns", filtered_df.shape[1])
    missing_col.metric("Missing Values", int(filtered_df.isna().sum().sum()))
    burnout_col.metric("Burnout Categories", filtered_df["burnout_level"].nunique())

    st.subheader("Filtered Dataset Preview")
    st.dataframe(filtered_df.head(20), use_container_width=True)

    left_col, right_col = st.columns(2)

    with left_col:
        st.subheader("Burnout Distribution")
        st.altair_chart(burnout_distribution_chart(filtered_df), use_container_width=True)

    with right_col:
        st.subheader("Burnout By Gender")
        st.altair_chart(burnout_by_gender_chart(filtered_df), use_container_width=True)

    st.subheader("Average Metrics By Burnout Level")
    st.altair_chart(average_metrics_chart(filtered_df), use_container_width=True)

    st.subheader("Correlation With Burnout")
    st.dataframe(correlation_table(filtered_df), use_container_width=True)

    st.subheader("What This Teaches")
    st.info(
        "The dashboard is useful for exploration, but the patterns here remain very flat. "
        "That is a real analytics lesson: sometimes the key insight is that the dataset "
        "does not strongly support the story you expected."
    )


if __name__ == "__main__":
    main()
