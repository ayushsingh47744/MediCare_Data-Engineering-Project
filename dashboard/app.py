# Import Required Libraries

import streamlit as st
import pandas as pd

from pathlib import Path
from datetime import datetime

from utils.athena_connection import run_query
from utils.queries import *

from components.sidebar import render_sidebar
from components.kpi_cards import render_kpis

# Import Pipeline Monitoring Component
from components.monitoring import render_monitoring

from components.charts import (
    bar_chart,
    horizontal_chart,
    donut_chart,
    line_chart,
    dynamic_analytics,
    identify_columns,
    format_name
)


# Dashboard Configuration

st.set_page_config(
    page_title="MediCare Analytics",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)


# Load Custom CSS

BASE_DIR = Path(__file__).resolve().parent

css_file = BASE_DIR / "assets" / "style.css"

if css_file.exists():

    st.markdown(
        f"<style>{css_file.read_text(encoding='utf-8')}</style>",
        unsafe_allow_html=True
    )


# Load Data From Athena

# Load Data and Fix Numeric Datatypes

def load_data(query):

    df = run_query(query)

    numeric_columns = [
        "total_admissions",
        "total_hospitals",
        "total_doctor_entries",
        "total_medical_conditions",
        "total_billing",
        "average_billing",
        "average_stay",
        "average_age",
        "emergency_admissions",
        "total_patients",
        "total_tests",
        "year",
        "month"
    ]

    for column in numeric_columns:

        if column in df.columns:

            df[column] = pd.to_numeric(
                df[column],
                errors="coerce"
            )

    return df


# Download Analytics Report

def download_report(df, filename):

    st.download_button(
        label="⬇ Download CSV Report",
        data=df.to_csv(index=False).encode("utf-8"),
        file_name=f"{filename}.csv",
        mime="text/csv"
    )


# Display Analytics Table

# Collapsible Detailed Analytics

def show_table(df, filename):

    with st.expander(
        "📋 View Detailed Analytics",
        expanded=False
    ):

        display_df = df.rename(
            columns={
                column: format_name(column)
                for column in df.columns
            }
        )

        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
            height=350
        )

        download_report(df, filename)

# Prepare Monthly Data

def prepare_monthly(df):

    df = df.copy()

    df["period"] = pd.to_datetime(
        {
            "year": df["year"].astype(int),
            "month": df["month"].astype(int),
            "day": 1
        }
    )

    return df.sort_values("period")


# Sidebar Navigation

page = render_sidebar()


# Dashboard Header

st.markdown(
    """
    <div class="dashboard-header">
        <h1>🏥 MediCare Analytics</h1>
        <p>
        Healthcare Data Engineering &
        Business Intelligence Platform
        </p>
    </div>
    """,
    unsafe_allow_html=True
)


# Main Dashboard

try:

    # =====================================
    # OVERVIEW
    # =====================================

    if page == "Overview":

        st.subheader("Healthcare Overview")

        kpis = load_data(OVERALL_KPIS)

        if kpis.empty:

            st.warning("No KPI data available.")

            st.stop()

        render_kpis(kpis.iloc[0])

        st.divider()

        monthly = prepare_monthly(
            load_data(MONTHLY_ANALYTICS)
        )

        col1, col2 = st.columns(2)

        with col1:

            line_chart(
                monthly,
                "period",
                "total_admissions",
                "Monthly Admission Trends"
            )

        with col2:

            line_chart(
                monthly,
                "period",
                "total_billing",
                "Monthly Billing Trends"
            )

        st.divider()

        st.subheader("Admission Analysis")

        admissions = load_data(
            ADMISSION_ANALYTICS
        )

        dynamic_analytics(
            admissions,
            "Admission Distribution"
        )


    # =====================================
    # HOSPITAL ANALYTICS
    # =====================================

    elif page == "Hospital Analytics":

        st.subheader("Hospital Performance")

        df = load_data(HOSPITAL_ANALYTICS)

        st.caption(
            "Analysis of the top 100 hospitals by billing."
        )

        col1, col2 = st.columns(2)

        with col1:

            metric = st.selectbox(
                "Compare By",
                [
                    "total_billing",
                    "total_admissions",
                    "average_billing",
                    "average_stay"
                ],
                format_func=format_name
            )

        with col2:

            top_n = st.slider(
                "Number of Hospitals",
                5, 20, 8
            )

        # Convert Selected Metric to Numeric

        df[metric] = pd.to_numeric(
            df[metric],
            errors="coerce"
        )

        top = df.dropna(subset=[metric]).nlargest(top_n, metric)

        horizontal_chart(
            top,
            "hospital",
            metric,
            f"Top {top_n} Hospitals"
        )

        selected = st.multiselect(
            "Select Hospitals to Compare",
            df["hospital"].tolist(),
            default=df["hospital"].head(3).tolist()
        )

        comparison = df[
            df["hospital"].isin(selected)
        ]

        if not comparison.empty:

            col3, col4 = st.columns(2)

            with col3:

                bar_chart(
                    comparison,
                    "hospital",
                    "total_admissions",
                    "Admissions Comparison"
                )

            with col4:

                bar_chart(
                    comparison,
                    "hospital",
                    "total_billing",
                    "Billing Comparison"
                )

        show_table(df, "hospital_analytics")


    # =====================================
    # DOCTOR ANALYTICS
    # =====================================

    elif page == "Doctor Analytics":

        st.subheader("Doctor Workload Analysis")

        df = load_data(DOCTOR_ANALYTICS)

        st.caption(
            "Analysis of the top 100 doctor entries "
            "by admissions."
        )

        top_n = st.slider(
            "Number of Doctors",
            5, 20, 8
        )

        col1, col2 = st.columns(2)

        with col1:

            horizontal_chart(
                df.nlargest(
                    top_n, "total_admissions"
                ),
                "doctor",
                "total_admissions",
                "Doctor Workload"
            )

        with col2:

            horizontal_chart(
                df.nlargest(
                    top_n, "total_billing"
                ),
                "doctor",
                "total_billing",
                "Doctor-wise Billing"
            )

        selected = st.multiselect(
            "Compare Doctors",
            df["doctor"].tolist(),
            default=df["doctor"].head(3).tolist()
        )

        comparison = df[
            df["doctor"].isin(selected)
        ]

        if not comparison.empty:

            bar_chart(
                comparison,
                "doctor",
                "average_stay",
                "Average Patient Stay"
            )

        show_table(df, "doctor_analytics")


    # =====================================
    # PATIENT ANALYTICS
    # =====================================

    elif page == "Patient Analytics":

        st.subheader("Patient Demographics")

        df = load_data(PATIENT_ANALYTICS)

        dynamic_analytics(
            df,
            "Patient Distribution"
        )

        show_table(df, "patient_analytics")


    # =====================================
    # MEDICAL CONDITIONS
    # =====================================

    elif page == "Medical Conditions":

        st.subheader("Medical Condition Analysis")

        df = load_data(MEDICAL_ANALYTICS)

        dynamic_analytics(
            df,
            "Medical Condition Distribution"
        )

        show_table(
            df,
            "medical_condition_analytics"
        )


    # =====================================
    # INSURANCE ANALYTICS
    # =====================================

    elif page == "Insurance Analytics":

        st.subheader("Insurance Provider Analysis")

        df = load_data(INSURANCE_ANALYTICS)

        dynamic_analytics(
            df,
            "Insurance Provider Comparison"
        )

        show_table(df, "insurance_analytics")


    # =====================================
    # ADMISSION ANALYTICS
    # =====================================

    elif page == "Admission Analytics":

        st.subheader("Hospital Admission Analysis")

        df = load_data(ADMISSION_ANALYTICS)

        dynamic_analytics(
            df,
            "Admission Type Analysis"
        )

        show_table(df, "admission_analytics")


    # =====================================
    # MONTHLY TRENDS
    # =====================================

    elif page == "Monthly Trends":

        st.subheader("Monthly Healthcare Trends")

        df = prepare_monthly(
            load_data(MONTHLY_ANALYTICS)
        )

        years = sorted(
            df["year"].unique().tolist()
        )

        selected_years = st.multiselect(
            "Select Years",
            years,
            default=years
        )

        filtered = df[
            df["year"].isin(selected_years)
        ]

        if filtered.empty:

            st.warning("Please select a year.")

        else:

            col1, col2 = st.columns(2)

            with col1:

                line_chart(
                    filtered,
                    "period",
                    "total_admissions",
                    "Monthly Admissions"
                )

            with col2:

                line_chart(
                    filtered,
                    "period",
                    "total_billing",
                    "Monthly Billing"
                )

            col3, col4 = st.columns(2)

            with col3:

                line_chart(
                    filtered,
                    "period",
                    "average_billing",
                    "Average Billing Trends"
                )

            with col4:

                line_chart(
                    filtered,
                    "period",
                    "average_stay",
                    "Average Stay Trends"
                )

            show_table(
                filtered,
                "monthly_analytics"
            )


    # =====================================
    # LABORATORY ANALYTICS
    # =====================================

    elif page == "Laboratory Analytics":

        st.subheader("Laboratory Test Analysis")

        df = load_data(TEST_ANALYTICS)

        dynamic_analytics(
            df,
            "Laboratory Test Distribution"
        )

        show_table(df, "test_analytics")
    # =====================================
    # PIPELINE MONITORING
    # =====================================

    elif page == "Pipeline Monitoring":

        render_monitoring()

    # =====================================
    # AI ASSISTANT
    # =====================================

    elif page == "AI Assistant":

        from components.chatbot import render_chatbot

        render_chatbot()

    # Dashboard Status

    if page != "AI Assistant":
        st.sidebar.success("Athena Query Successful")

    st.sidebar.caption(
        "Page loaded: "
        + datetime.now().strftime("%d %b %Y, %H:%M")
    )


# Error Handling

except Exception as error:

    st.error(
        "Unable to load analytics. "
        "Please check AWS connectivity and table schema."
    )

    with st.expander("Error Details"):

        st.exception(error)


# Dashboard Footer

st.divider()

st.markdown(
    """
    <div class="dashboard-footer">
        MediCare Healthcare Analytics |
        Powered by AWS, Databricks & Streamlit
    </div>
    """,
    unsafe_allow_html=True
)
