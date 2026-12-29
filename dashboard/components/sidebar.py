# ==========================================
# IMPORT REQUIRED LIBRARIES
# ==========================================

import streamlit as st
from streamlit_option_menu import option_menu


# ==========================================
# RENDER INTERACTIVE SIDEBAR
# ==========================================

def render_sidebar():

    with st.sidebar:

        # ==================================
        # SIDEBAR BRANDING
        # ==================================

        st.markdown(
            """
            <div class="sidebar-brand">
                <h2>🏥 MediCare</h2>
                <p>Healthcare Intelligence Platform</p>
            </div>
            """,
            unsafe_allow_html=True
        )


        # ==================================
        # INTERACTIVE NAVIGATION
        # ==================================

        page = option_menu(

            menu_title=None,

            options=[
                "Overview",
                "Hospital Analytics",
                "Doctor Analytics",
                "Patient Analytics",
                "Medical Conditions",
                "Insurance Analytics",
                "Admission Analytics",
                "Monthly Trends",
                "Laboratory Analytics",
                "Pipeline Monitoring",
                "AI Assistant"
            ],

            icons=[
                "grid-1x2-fill",
                "hospital",
                "person-badge",
                "people",
                "heart-pulse",
                "shield-check",
                "clipboard-data",
                "graph-up-arrow",
                "clipboard2-pulse",
                "activity",
                "robot"
            ],

            default_index=0,

            key="medicare_navigation",

            styles={

                "container": {
                    "padding": "0!important",
                    "margin": "0!important",
                    "background-color": "#101827"
                },

                "icon": {
                    "color": "#94A3B8",
                    "font-size": "15px"
                },

                "nav-link": {
                    "font-size": "13px",
                    "font-weight": "500",
                    "text-align": "left",
                    "margin": "2px 0",
                    "padding": "7px 10px",
                    "line-height": "1.4",
                    "border-radius": "7px",
                    "color": "#E2E8F0",
                    "--hover-color": "#1E293B"
                },

                "nav-link-selected": {
                    "background-color": "#134E4A",
                    "color": "#5EEAD4",
                    "font-weight": "600"
                }
            }
        )


        # ==================================
        # DATA INFRASTRUCTURE
        # ==================================

        st.divider()

        with st.expander(
            "☁️ Data Infrastructure",
            expanded=False
        ):

            st.caption("Amazon S3")
            st.caption("Databricks")
            st.caption("AWS Glue")
            st.caption("Amazon Athena")
            st.caption("AWS Step Functions")
            st.caption("Amazon SNS")
            st.caption("Amazon EventBridge")


        # ==================================
        # REFRESH DASHBOARD DATA
        # ==================================

        if st.button(
            "🔄 Refresh Data",
            use_container_width=True,
            key="refresh_dashboard"
        ):

            st.cache_data.clear()
            st.rerun()


        # ==================================
        # SIDEBAR FOOTER
        # ==================================

        st.caption("MediCare Analytics v2.0")


    return page
