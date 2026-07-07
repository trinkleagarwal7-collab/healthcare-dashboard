"""
Healthcare Analytics Dashboard
--------------------------------
A Streamlit app for exploring patient data: demographics, disease
distribution, BMI, blood pressure, and gender breakdowns, with
summary KPI cards.

Run with:
    streamlit run healthcare_dashboard.py

Expected CSV columns (case-insensitive, flexible matching is attempted):
    age, gender, disease (or diagnosis/condition), bmi,
    systolic_bp (or bp_systolic), diastolic_bp (or bp_diastolic)

If your column names differ, use the "Map Columns" section that appears
after upload to tell the app which column is which.
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go

# --------------------------------------------------------------------------
# Page config
# --------------------------------------------------------------------------
st.set_page_config(
    page_title="Healthcare Analytics Dashboard",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

CANDIDATE_COLUMNS = {
    "age": ["age", "patient_age", "age_years"],
    "gender": ["gender", "sex"],
    "disease": ["disease", "diagnosis", "condition", "disease_name"],
    "bmi": ["bmi", "body_mass_index"],
    "systolic_bp": ["systolic_bp", "bp_systolic", "systolic", "sbp"],
    "diastolic_bp": ["diastolic_bp", "bp_diastolic", "diastolic", "dbp"],
}


def guess_column(df_columns, candidates):
    lower_map = {c.lower().strip(): c for c in df_columns}
    for cand in candidates:
        if cand in lower_map:
            return lower_map[cand]
    return None


def bmi_category(bmi):
    if pd.isna(bmi):
        return "Unknown"
    if bmi < 18.5:
        return "Underweight"
    elif bmi < 25:
        return "Normal"
    elif bmi < 30:
        return "Overweight"
    else:
        return "Obese"


def bp_category(systolic, diastolic):
    if pd.isna(systolic) or pd.isna(diastolic):
        return "Unknown"
    if systolic < 120 and diastolic < 80:
        return "Normal"
    elif 120 <= systolic < 130 and diastolic < 80:
        return "Elevated"
    elif (130 <= systolic < 140) or (80 <= diastolic < 90):
        return "Hypertension Stage 1"
    elif systolic >= 140 or diastolic >= 90:
        return "Hypertension Stage 2"
    else:
        return "Unknown"


def age_bucket(age):
    if pd.isna(age):
        return "Unknown"
    age = int(age)
    if age < 18:
        return "0-17"
    elif age < 30:
        return "18-29"
    elif age < 45:
        return "30-44"
    elif age < 60:
        return "45-59"
    elif age < 75:
        return "60-74"
    else:
        return "75+"


AGE_ORDER = ["0-17", "18-29", "30-44", "45-59", "60-74", "75+", "Unknown"]
BMI_ORDER = ["Underweight", "Normal", "Overweight", "Obese", "Unknown"]
BP_ORDER = [
    "Normal",
    "Elevated",
    "Hypertension Stage 1",
    "Hypertension Stage 2",
    "Unknown",
]


@st.cache_data
def load_sample_data(n=500):
    rng = np.random.default_rng(42)
    genders = rng.choice(["Male", "Female", "Other"], size=n, p=[0.48, 0.48, 0.04])
    ages = rng.integers(1, 95, size=n)
    diseases = rng.choice(
        [
            "Hypertension",
            "Diabetes",
            "Asthma",
            "Heart Disease",
            "Obesity",
            "None",
            "Arthritis",
            "COPD",
        ],
        size=n,
        p=[0.18, 0.15, 0.1, 0.12, 0.1, 0.2, 0.08, 0.07],
    )
    bmi = np.clip(rng.normal(27, 5.5, size=n), 14, 55)
    systolic = np.clip(rng.normal(125, 15, size=n), 85, 200).astype(int)
    diastolic = np.clip(rng.normal(80, 10, size=n), 55, 130).astype(int)

    return pd.DataFrame(
        {
            "age": ages,
            "gender": genders,
            "disease": diseases,
            "bmi": np.round(bmi, 1),
            "systolic_bp": systolic,
            "diastolic_bp": diastolic,
        }
    )


# --------------------------------------------------------------------------
# Sidebar - Data upload
# --------------------------------------------------------------------------
st.sidebar.title("🏥 Dashboard Controls")
st.sidebar.markdown("### 1. Patient Data")

uploaded_file = st.sidebar.file_uploader(
    "Upload patient data (CSV or Excel)", type=["csv", "xlsx", "xls"]
)

use_sample = False
if uploaded_file is None:
    use_sample = st.sidebar.checkbox("Use sample demo data instead", value=True)

if uploaded_file is not None:
    try:
        if uploaded_file.name.endswith(".csv"):
            raw_df = pd.read_csv(uploaded_file)
        else:
            raw_df = pd.read_excel(uploaded_file)
        st.sidebar.success(f"Loaded {len(raw_df):,} records.")
    except Exception as e:
        st.sidebar.error(f"Could not read file: {e}")
        st.stop()
elif use_sample:
    raw_df = load_sample_data()
else:
    st.title("🏥 Healthcare Analytics Dashboard")
    st.info("👈 Upload a patient CSV/Excel file, or check 'Use sample demo data' in the sidebar to explore the dashboard.")
    st.stop()

# --------------------------------------------------------------------------
# Column mapping
# --------------------------------------------------------------------------
st.sidebar.markdown("### 2. Map Columns")
st.sidebar.caption("Auto-detected — adjust if incorrect.")

cols = list(raw_df.columns)
none_option = "-- None --"
col_options = [none_option] + cols

mapping = {}
for field, candidates in CANDIDATE_COLUMNS.items():
    guess = guess_column(cols, candidates)
    default_idx = col_options.index(guess) if guess in col_options else 0
    mapping[field] = st.sidebar.selectbox(
        f"{field.replace('_', ' ').title()}",
        col_options,
        index=default_idx,
        key=f"map_{field}",
    )

required_ok = mapping["age"] != none_option and mapping["gender"] != none_option
if not required_ok:
    st.warning("Please map at least the **Age** and **Gender** columns in the sidebar to continue.")
    st.stop()

# Build working dataframe with standardized column names
df = pd.DataFrame()
for field, col in mapping.items():
    if col != none_option:
        df[field] = raw_df[col]

# Type coercion
df["age"] = pd.to_numeric(df["age"], errors="coerce")
if "bmi" in df.columns:
    df["bmi"] = pd.to_numeric(df["bmi"], errors="coerce")
if "systolic_bp" in df.columns:
    df["systolic_bp"] = pd.to_numeric(df["systolic_bp"], errors="coerce")
if "diastolic_bp" in df.columns:
    df["diastolic_bp"] = pd.to_numeric(df["diastolic_bp"], errors="coerce")

df["age_group"] = df["age"].apply(age_bucket)
if "bmi" in df.columns:
    df["bmi_category"] = df["bmi"].apply(bmi_category)
if "systolic_bp" in df.columns and "diastolic_bp" in df.columns:
    df["bp_category"] = df.apply(
        lambda r: bp_category(r["systolic_bp"], r["diastolic_bp"]), axis=1
    )

# --------------------------------------------------------------------------
# Sidebar - Filters
# --------------------------------------------------------------------------
st.sidebar.markdown("### 3. Filters")

min_age, max_age = int(np.nanmin(df["age"])), int(np.nanmax(df["age"]))
age_range = st.sidebar.slider("Age range", min_age, max_age, (min_age, max_age))

gender_opts = sorted(df["gender"].dropna().unique().tolist())
gender_sel = st.sidebar.multiselect("Gender", gender_opts, default=gender_opts)

if "disease" in df.columns:
    disease_opts = sorted(df["disease"].dropna().unique().tolist())
    disease_sel = st.sidebar.multiselect("Disease / Condition", disease_opts, default=disease_opts)
else:
    disease_sel = None

filtered = df[(df["age"] >= age_range[0]) & (df["age"] <= age_range[1])]
if gender_sel:
    filtered = filtered[filtered["gender"].isin(gender_sel)]
if disease_sel is not None:
    filtered = filtered[filtered["disease"].isin(disease_sel)]

st.sidebar.markdown("---")
st.sidebar.caption(f"Showing **{len(filtered):,}** of **{len(df):,}** records after filters.")

# --------------------------------------------------------------------------
# Header
# --------------------------------------------------------------------------
st.title("🏥 Healthcare Analytics Dashboard")
st.caption("Upload patient data, explore demographics, and monitor key clinical indicators.")

with st.expander("Preview raw data"):
    st.dataframe(raw_df.head(20), use_container_width=True)

# --------------------------------------------------------------------------
# KPI Cards
# --------------------------------------------------------------------------
st.markdown("## 📊 Key Metrics")

k1, k2, k3, k4, k5 = st.columns(5)

k1.metric("Total Patients", f"{len(filtered):,}")

avg_age = filtered["age"].mean()
k2.metric("Average Age", f"{avg_age:.1f} yrs" if pd.notna(avg_age) else "N/A")

if "bmi" in filtered.columns:
    avg_bmi = filtered["bmi"].mean()
    k3.metric("Average BMI", f"{avg_bmi:.1f}" if pd.notna(avg_bmi) else "N/A")
else:
    k3.metric("Average BMI", "N/A")

if "systolic_bp" in filtered.columns and "diastolic_bp" in filtered.columns:
    avg_sys = filtered["systolic_bp"].mean()
    avg_dia = filtered["diastolic_bp"].mean()
    if pd.notna(avg_sys) and pd.notna(avg_dia):
        k4.metric("Average BP", f"{avg_sys:.0f}/{avg_dia:.0f}")
    else:
        k4.metric("Average BP", "N/A")
else:
    k4.metric("Average BP", "N/A")

if "disease" in filtered.columns:
    most_common = (
        filtered.loc[filtered["disease"].astype(str).str.lower() != "none", "disease"]
        .mode()
    )
    top_disease = most_common.iloc[0] if not most_common.empty else "N/A"
    k5.metric("Top Condition", str(top_disease))
else:
    k5.metric("Top Condition", "N/A")

# Secondary KPI row: risk flags
if "bmi" in filtered.columns or "bp_category" in filtered.columns:
    k6, k7, k8, k9 = st.columns(4)
    if "bmi_category" in filtered.columns:
        obese_pct = (filtered["bmi_category"] == "Obese").mean() * 100
        k6.metric("Obesity Rate", f"{obese_pct:.1f}%")
        overweight_plus_pct = filtered["bmi_category"].isin(["Overweight", "Obese"]).mean() * 100
        k7.metric("Overweight+ Rate", f"{overweight_plus_pct:.1f}%")
    if "bp_category" in filtered.columns:
        htn_pct = filtered["bp_category"].isin(
            ["Hypertension Stage 1", "Hypertension Stage 2"]
        ).mean() * 100
        k8.metric("Hypertension Rate", f"{htn_pct:.1f}%")
    female_pct = (filtered["gender"].str.lower() == "female").mean() * 100 if len(filtered) else 0
    k9.metric("% Female", f"{female_pct:.1f}%")

st.markdown("---")

# --------------------------------------------------------------------------
# Tabs for detailed analysis
# --------------------------------------------------------------------------
tab_age, tab_disease, tab_bmi, tab_bp, tab_gender = st.tabs(
    ["👥 Age Distribution", "🦠 Disease Distribution", "⚖️ BMI Analysis", "💓 Blood Pressure", "⚧ Gender Analysis"]
)

# ---------------- Age Distribution ----------------
with tab_age:
    st.subheader("Age Distribution")
    col1, col2 = st.columns([2, 1])

    with col1:
        fig = px.histogram(
            filtered, x="age", nbins=20, color_discrete_sequence=["#2E86AB"],
            labels={"age": "Age"}, title="Age Histogram"
        )
        fig.update_layout(bargap=0.05)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        age_group_counts = (
            filtered["age_group"].value_counts().reindex(AGE_ORDER).dropna()
        )
        fig2 = px.pie(
            names=age_group_counts.index, values=age_group_counts.values,
            title="Age Group Share", hole=0.4
        )
        st.plotly_chart(fig2, use_container_width=True)

    st.markdown("#### Age Group Breakdown")
    st.dataframe(
        age_group_counts.rename("Patient Count").to_frame(),
        use_container_width=True,
    )

# ---------------- Disease Distribution ----------------
with tab_disease:
    st.subheader("Disease Distribution")
    if "disease" in filtered.columns:
        disease_counts = filtered["disease"].value_counts().reset_index()
        disease_counts.columns = ["Disease", "Count"]

        col1, col2 = st.columns([2, 1])
        with col1:
            fig = px.bar(
                disease_counts.sort_values("Count", ascending=True),
                x="Count", y="Disease", orientation="h",
                color="Count", color_continuous_scale="Blues",
                title="Patients by Disease / Condition"
            )
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            fig2 = px.pie(disease_counts, names="Disease", values="Count", title="Disease Share", hole=0.4)
            st.plotly_chart(fig2, use_container_width=True)

        st.markdown("#### Disease Prevalence by Age Group")
        cross = pd.crosstab(filtered["age_group"], filtered["disease"])
        cross = cross.reindex(AGE_ORDER).dropna(how="all")
        fig3 = px.imshow(
            cross, text_auto=True, aspect="auto",
            labels=dict(x="Disease", y="Age Group", color="Count"),
            title="Disease vs Age Group Heatmap"
        )
        st.plotly_chart(fig3, use_container_width=True)
    else:
        st.info("No disease/diagnosis column mapped. Please map it in the sidebar.")

# ---------------- BMI Analysis ----------------
with tab_bmi:
    st.subheader("BMI Analysis")
    if "bmi" in filtered.columns:
        col1, col2 = st.columns(2)
        with col1:
            fig = px.histogram(
                filtered, x="bmi", nbins=25, color_discrete_sequence=["#F18F01"],
                title="BMI Distribution"
            )
            fig.add_vline(x=18.5, line_dash="dash", line_color="gray")
            fig.add_vline(x=25, line_dash="dash", line_color="gray")
            fig.add_vline(x=30, line_dash="dash", line_color="gray")
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            bmi_counts = filtered["bmi_category"].value_counts().reindex(BMI_ORDER).dropna()
            fig2 = px.bar(
                x=bmi_counts.index, y=bmi_counts.values,
                labels={"x": "BMI Category", "y": "Patients"},
                color=bmi_counts.index,
                color_discrete_map={
                    "Underweight": "#89CFF0", "Normal": "#77DD77",
                    "Overweight": "#FFD580", "Obese": "#FF6961", "Unknown": "#CCCCCC"
                },
                title="BMI Category Breakdown"
            )
            st.plotly_chart(fig2, use_container_width=True)

        if "gender" in filtered.columns:
            st.markdown("#### BMI by Gender")
            fig3 = px.box(filtered, x="gender", y="bmi", color="gender", title="BMI Distribution by Gender")
            st.plotly_chart(fig3, use_container_width=True)
    else:
        st.info("No BMI column mapped. Please map it in the sidebar.")

# ---------------- Blood Pressure Analysis ----------------
with tab_bp:
    st.subheader("Blood Pressure Analysis")
    if "systolic_bp" in filtered.columns and "diastolic_bp" in filtered.columns:
        col1, col2 = st.columns(2)
        with col1:
            fig = px.scatter(
                filtered, x="systolic_bp", y="diastolic_bp",
                color="bp_category",
                color_discrete_map={
                    "Normal": "#77DD77", "Elevated": "#FFD580",
                    "Hypertension Stage 1": "#FFA07A",
                    "Hypertension Stage 2": "#FF6961", "Unknown": "#CCCCCC"
                },
                title="Systolic vs Diastolic BP",
                labels={"systolic_bp": "Systolic (mmHg)", "diastolic_bp": "Diastolic (mmHg)"}
            )
            st.plotly_chart(fig, use_container_width=True)
        with col2:
            bp_counts = filtered["bp_category"].value_counts().reindex(BP_ORDER).dropna()
            fig2 = px.pie(
                names=bp_counts.index, values=bp_counts.values,
                title="BP Category Share", hole=0.4,
                color=bp_counts.index,
                color_discrete_map={
                    "Normal": "#77DD77", "Elevated": "#FFD580",
                    "Hypertension Stage 1": "#FFA07A",
                    "Hypertension Stage 2": "#FF6961", "Unknown": "#CCCCCC"
                }
            )
            st.plotly_chart(fig2, use_container_width=True)

        st.markdown("#### BP Trend by Age Group")
        bp_by_age = filtered.groupby("age_group")[["systolic_bp", "diastolic_bp"]].mean().reindex(AGE_ORDER).dropna()
        fig3 = go.Figure()
        fig3.add_trace(go.Scatter(x=bp_by_age.index, y=bp_by_age["systolic_bp"], mode="lines+markers", name="Systolic"))
        fig3.add_trace(go.Scatter(x=bp_by_age.index, y=bp_by_age["diastolic_bp"], mode="lines+markers", name="Diastolic"))
        fig3.update_layout(title="Average BP by Age Group", xaxis_title="Age Group", yaxis_title="mmHg")
        st.plotly_chart(fig3, use_container_width=True)
    else:
        st.info("No blood pressure columns mapped. Please map Systolic/Diastolic BP in the sidebar.")

# ---------------- Gender Analysis ----------------
with tab_gender:
    st.subheader("Gender Analysis")
    col1, col2 = st.columns(2)
    with col1:
        gender_counts = filtered["gender"].value_counts()
        fig = px.pie(names=gender_counts.index, values=gender_counts.values, title="Gender Distribution", hole=0.4)
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        fig2 = px.histogram(
            filtered, x="age", color="gender", barmode="overlay", opacity=0.6,
            title="Age Distribution by Gender"
        )
        st.plotly_chart(fig2, use_container_width=True)

    if "disease" in filtered.columns:
        st.markdown("#### Disease Prevalence by Gender")
        cross_gender = pd.crosstab(filtered["gender"], filtered["disease"])
        fig3 = px.imshow(
            cross_gender, text_auto=True, aspect="auto",
            labels=dict(x="Disease", y="Gender", color="Count"),
            title="Disease vs Gender Heatmap"
        )
        st.plotly_chart(fig3, use_container_width=True)

    if "bmi" in filtered.columns and "systolic_bp" in filtered.columns:
        st.markdown("#### Average Clinical Metrics by Gender")
        summary_cols = ["age", "bmi", "systolic_bp", "diastolic_bp"]
        summary_cols = [c for c in summary_cols if c in filtered.columns]
        gender_summary = filtered.groupby("gender")[summary_cols].mean().round(1)
        st.dataframe(gender_summary, use_container_width=True)

# --------------------------------------------------------------------------
# Footer / Export
# --------------------------------------------------------------------------
st.markdown("---")
st.markdown("### 📥 Export Filtered Data")
csv = filtered.to_csv(index=False).encode("utf-8")
st.download_button("Download filtered data as CSV", data=csv, file_name="filtered_patient_data.csv", mime="text/csv")

st.caption("Built with Streamlit · Data is processed locally in your browser session and is not stored.")
