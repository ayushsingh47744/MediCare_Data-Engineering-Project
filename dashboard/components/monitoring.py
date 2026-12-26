# Import Required Libraries

import os
import hmac
import streamlit as st
import plotly.express as px
import pandas as pd

from datetime import datetime, timezone

from utils.pipeline_monitor import (
    get_executions,
    get_execution_details,
    get_execution_history,
    get_gold_files,
    start_pipeline
)

from utils.athena_connection import run_query


# Render Pipeline Monitoring Dashboard

def render_monitoring():

    st.subheader("Pipeline Monitoring")

    st.caption(
        "AWS pipeline execution, data quality "
        "and Gold Layer monitoring."
    )


    # Monitoring Controls

    col1, col2 = st.columns(2)

    with col1:

        if st.button(
            "Refresh Monitoring",
            width="stretch"
        ):

            st.cache_data.clear()

            st.rerun()

    with col2:

        # Admin Password Protection

        admin_password = os.getenv(
            "ADMIN_PASSWORD", ""
        )

        entered_password = st.text_input(
            "Admin Password",
            type="password",
            placeholder="Enter admin password",
            key="monitoring_admin_password"
        )

        is_admin = bool(admin_password) and hmac.compare_digest(
            entered_password.encode("utf-8"),
            admin_password.encode("utf-8")
        )

        if is_admin:

            st.success("Admin access granted.")

        else:

            st.caption(
                "Only authorized administrators "
                "can execute the ETL pipeline."
            )


        # Pipeline Execution Confirmation

        confirmed = st.checkbox(
            "Confirm AWS ETL execution",
            disabled=not is_admin,
            key="monitoring_execution_confirmation"
        )


        # Protected Pipeline Execution

        if st.button(
            "Run ETL Pipeline",
            width="stretch",
            disabled=not (confirmed and is_admin),
            key="monitoring_run_pipeline"
        ) and confirmed and is_admin:

            try:

                execution_arn = start_pipeline(entered_password)

                st.success(
                    "ETL pipeline started."
                )

                st.code(execution_arn)

            except RuntimeError as error:

                st.warning(str(error))

            except Exception:

                st.error(
                    "Unable to start the ETL pipeline. "
                    "Please check AWS configuration."
                )


    st.divider()


    # Fetch Pipeline Executions

    executions = get_executions()


    # Pipeline Status Cards

    if not executions.empty:

        latest = executions.iloc[0]

        successful = int(
            (executions["Status"] == "SUCCEEDED").sum()
        )

        failed = int(
            executions["Status"].isin([
                "FAILED",
                "TIMED_OUT",
                "ABORTED"
            ]).sum()
        )

        running = int(
            (executions["Status"] == "RUNNING").sum()
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Latest Status",
            latest["Status"]
        )

        col2.metric(
            "Successful Runs",
            successful
        )

        col3.metric(
            "Failed Runs",
            failed
        )

        col4.metric(
            "Running",
            running
        )

        st.caption(
            "Metrics based on the latest 20 executions."
        )

        if latest["Status"] == "SUCCEEDED":

            st.success(
                "Latest AWS ETL pipeline completed successfully."
            )

        elif latest["Status"] == "RUNNING":

            st.info(
                "ETL pipeline is currently running."
            )

        else:

            st.warning(
                f"Latest status: {latest['Status']}"
            )


        # Execution Charts

        col1, col2 = st.columns(2)

        with col1:

            status_data = (
                executions["Status"]
                .value_counts()
                .reset_index()
            )

            status_data.columns = [
                "Status", "Count"
            ]

            fig = px.pie(
                status_data,
                names="Status",
                values="Count",
                hole=0.65,
                title="Execution Status Distribution",
                color="Status",
                color_discrete_map={
                    "SUCCEEDED": "#14B8A6",
                    "FAILED": "#EF4444",
                    "RUNNING": "#3B82F6",
                    "TIMED_OUT": "#F59E0B",
                    "ABORTED": "#94A3B8"
                }
            )

            st.plotly_chart(
                fig,
                width="stretch",
                config={
                    "displaylogo": False,
                    "scrollZoom": False
                }
            )

        with col2:

            completed = executions.dropna(
                subset=["Duration (Seconds)"]
            ).sort_values("Started At")

            fig = px.line(
                completed,
                x="Started At",
                y="Duration (Seconds)",
                markers=True,
                title="Execution Duration Trend"
            )

            fig.update_traces(
                line_color="#14B8A6"
            )

            st.plotly_chart(
                fig,
                width="stretch",
                config={
                    "displaylogo": False,
                    "scrollZoom": False
                }
            )


        # Execution History

        st.subheader("Recent Pipeline Executions")

        st.dataframe(
            executions.drop(columns=["ARN"]),
            width="stretch",
            hide_index=True
        )


        # Individual Execution Details

        with st.expander("Inspect Execution Details"):

            selected_arn = st.selectbox(
                "Select Execution",
                executions["ARN"].tolist(),
                format_func=lambda arn: arn.split(":")[-1]
            )

            details = get_execution_details(
                selected_arn
            )

            st.write(
                "Status:", details["status"]
            )

            if details.get("error"):

                st.error(
                    "This execution encountered an error."
                )

            history = get_execution_history(
                selected_arn
            )

            st.dataframe(
                history,
                width="stretch",
                hide_index=True
            )

    else:

        st.info("No pipeline executions found.")


    st.divider()


    # Gold Layer Monitoring

    st.subheader("S3 Gold Layer Monitoring")

    files = get_gold_files()

    if not files.empty:

        last_updated = pd.to_datetime(
            files["Last Modified"],
            utc=True
        ).max()

        age_hours = (
            datetime.now(timezone.utc)
            - last_updated
        ).total_seconds() / 3600

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "Parquet Files",
            len(files)
        )

        col2.metric(
            "Total Storage",
            f"{files['Size (KB)'].sum() / 1024:.2f} MB"
        )

        col3.metric(
            "Data Age",
            f"{age_hours:.1f} Hours"
        )

        st.caption(
            f"Last S3 update: {last_updated}"
        )

        st.dataframe(
            files.drop(columns=["S3 Key"]),
            width="stretch",
            hide_index=True
        )

    else:

        st.warning("No Gold Parquet files found.")


    st.divider()


    # Historical Data Quality Results

    st.subheader("Data Quality Overview")

    st.caption(
        "Baseline results from the completed "
        "Databricks data quality validation."
    )

    raw_records = 55500

    duplicates = 534

    rejected = 106

    clean_records = 54860

    quality_rate = (
        clean_records / raw_records
    ) * 100

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Raw Records",
        f"{raw_records:,}"
    )

    col2.metric(
        "Duplicates Removed",
        f"{duplicates:,}"
    )

    col3.metric(
        "Rejected Records",
        f"{rejected:,}"
    )

    col4.metric(
        "Clean Records",
        f"{clean_records:,}"
    )

    st.progress(quality_rate / 100)

    st.caption(
        f"Clean Record Rate: {quality_rate:.2f}%"
    )


    # Live Athena Record Validation

    st.subheader("Athena Data Validation")

    df = run_query(
        "SELECT total_admissions FROM overall_kpis"
    )

    if not df.empty:

        current_records = int(
            df.iloc[0]["total_admissions"]
        )

        if current_records == clean_records:

            st.success(
                f"Baseline reconciliation passed: "
                f"{current_records:,} admissions."
            )

        else:

            st.warning(
                f"Current admissions: {current_records:,}. "
                "Baseline reconciliation requires review."
            )

    else:

        st.warning("No Athena KPI data found.")


