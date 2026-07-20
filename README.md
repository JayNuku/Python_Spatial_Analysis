# Student Burnout Data Analytics Project

This project uses `student_mental_health_burnout.csv` to learn data analytics by building a real Python project.

The goal is not only to make charts, but to practice the normal analytics workflow:

1. Ask questions about the data.
2. Load and inspect the dataset.
3. Check for missing values and data quality issues.
4. Explore patterns with summaries and charts.
5. Turn findings into conclusions.
6. Question whether the data truly supports those conclusions.

## Project question

What patterns appear in student burnout, and which student factors seem most related to burnout?

## Files

- `student_burnout_project.py` runs the analysis.
- `streamlit_app.py` runs the interactive dashboard.
- `student_mental_health_burnout.csv` is the dataset.
- `outputs/` stores the generated report and charts.

## Setup

Create and activate the virtual environment if needed:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run the project

```bash
./.venv/bin/python student_burnout_project.py
```

## Run the dashboard

```bash
./.venv/bin/streamlit run streamlit_app.py
```

Then open the local URL shown in the terminal, usually `http://localhost:8501`.

## What you will learn

- How to load a CSV with `pandas`
- How to inspect rows, columns, and missing values
- How to group data and calculate averages
- How to compare categories such as burnout levels
- How to create charts with `matplotlib` and `seaborn`
- How to add interactivity with `Streamlit`
- How to think critically about whether a dataset looks realistic

## Important learning point

This dataset appears very clean and evenly balanced. Early analysis also suggests that many features have almost identical averages across burnout groups.

That matters because data analytics is not just about producing output. It is also about checking whether the dataset contains believable and useful signal. If the patterns are too flat or too perfect, that is a finding too.

## Next ideas

- Add a Jupyter notebook version of the project
- Compare burnout by course, gender, and year
- Train a simple machine learning model after the EDA stage
