# Import Streamlit

import streamlit as st


# Render Overall KPI Cards

def render_kpis(data):

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Total Admissions",
        f"{int(data['total_admissions']):,}"
    )

    col2.metric(
        "Total Hospitals",
        f"{int(data['total_hospitals']):,}"
    )

    col3.metric(
        "Total Billing",
        f"{float(data['total_billing']) / 1e9:.2f}B"
    )

    col4.metric(
        "Average Stay",
        f"{float(data['average_stay']):.2f} Days"
    )

    col5, col6, col7, col8 = st.columns(4)

    col5.metric(
        "Doctor Entries",
        f"{int(data['total_doctor_entries']):,}"
    )

    col6.metric(
        "Medical Conditions",
        int(data['total_medical_conditions'])
    )

    col7.metric(
        "Average Billing",
        f"{float(data['average_billing']):,.2f}"
    )

    col8.metric(
        "Emergency Admissions",
        f"{int(data['emergency_admissions']):,}"
    )