# ==========================================
# IMPORT REQUIRED LIBRARIES
# ==========================================

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


# ==========================================
# PROFESSIONAL CHART COLOR PALETTE
# ==========================================

COLORS = [
    "#3B82F6",
    "#A78BFA",
    "#F59E0B",
    "#EC4899",
    "#22C55E",
    "#F97316",
    "#6366F1",
    "#38BDF8"
]

BAR_GRADIENT = [
    "#4338CA",
    "#818CF8",
    "#C4B5FD"
]

HORIZONTAL_GRADIENT = [
    "#1D4ED8",
    "#3B82F6",
    "#93C5FD"
]

GRADIENT = BAR_GRADIENT

CHART_BACKGROUND = "#111C2E"
TEXT_COLOR = "#E2E8F0"
MUTED_COLOR = "#94A3B8"
GRID_COLOR = "#263449"


# ==========================================
# CHART CONFIGURATION
# ==========================================

CHART_CONFIG = {
    "displaylogo": False,
    "scrollZoom": False,
    "responsive": True,
    "displayModeBar": "hover",
    "modeBarButtonsToRemove": [
        "lasso2d",
        "select2d"
    ]
}


# ==========================================
# FORMAT COLUMN NAMES
# ==========================================

def format_name(name):

    return str(name).replace("_", " ").title()


# ==========================================
# COMMON CHART STYLING
# ==========================================

def style_chart(fig, height=380):

    fig.update_layout(

        template="plotly_dark",

        paper_bgcolor=CHART_BACKGROUND,
        plot_bgcolor=CHART_BACKGROUND,

        height=height,

        font=dict(
            family="Arial",
            size=13,
            color=TEXT_COLOR
        ),

        title=dict(
            font=dict(
                size=17,
                color="#F1F5F9"
            ),
            x=0.02,
            xanchor="left"
        ),

        margin=dict(
            l=20,
            r=30,
            t=60,
            b=35
        ),

        hoverlabel=dict(
            bgcolor="#1E293B",
            font_size=13,
            font_color="#FFFFFF",
            bordercolor="#475569"
        ),

        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.15,
            xanchor="center",
            x=0.5,
            font=dict(size=12)
        ),

        bargap=0.28,

        dragmode=False,

        coloraxis_showscale=False
    )

    fig.update_xaxes(

        showgrid=False,
        zeroline=False,
        showline=False,
        automargin=True,

        tickfont=dict(
            size=12,
            color=MUTED_COLOR
        ),

        title_font=dict(
            size=13,
            color=MUTED_COLOR
        )
    )

    fig.update_yaxes(

        showgrid=True,
        gridcolor=GRID_COLOR,
        zeroline=False,
        showline=False,
        automargin=True,

        tickfont=dict(
            size=12,
            color=MUTED_COLOR
        ),

        title_font=dict(
            size=13,
            color=MUTED_COLOR
        )
    )

    return fig


# ==========================================
# VERTICAL BAR CHART - PURPLE
# ==========================================

def bar_chart(df, x, y, title, height=380):

    if df.empty:

        st.info("No data available.")
        return

    fig = px.bar(

        df,

        x=x,
        y=y,

        title=title,

        color=y,

        color_continuous_scale=BAR_GRADIENT,

        text=y,

        labels={
            x: format_name(x),
            y: format_name(y)
        }
    )

    fig.update_traces(

        texttemplate="%{y:,.2~f}",

        textposition="outside",

        textfont=dict(
            size=12,
            color=TEXT_COLOR
        ),

        marker_line_width=0,

        cliponaxis=False,

        hovertemplate=(
            "%{x}<br>"
            + format_name(y)
            + ": %{y:,.2f}"
            + "<extra></extra>"
        )
    )

    fig.update_layout(
        showlegend=False
    )

    fig.update_yaxes(
        rangemode="tozero"
    )

    fig = style_chart(fig, height)

    st.plotly_chart(

        fig,

        use_container_width=True,

        config=CHART_CONFIG
    )


# ==========================================
# HORIZONTAL BAR CHART - BLUE
# ==========================================

def horizontal_chart(df, x, y, title, height=380):
    x, y = y, x

    if df.empty:

        st.info("No data available.")
        return

    chart_df = df.copy()

    chart_df = chart_df.sort_values(
        by=x,
        ascending=True
    )

    fig = px.bar(

        chart_df,

        x=x,
        y=y,

        orientation="h",

        title=title,

        color=y,
        color_discrete_sequence=px.colors.qualitative.Plotly,

        text=x,

        labels={
            x: format_name(x),
            y: format_name(y)
        }
    )

    fig.update_traces(

        texttemplate="%{x:,.2~f}",

        textposition="outside",

        textfont=dict(
            size=12,
            color=TEXT_COLOR
        ),

        marker_line_width=0,

        cliponaxis=False,

        hovertemplate=(
            "%{y}<br>"
            + format_name(x)
            + ": %{x:,.2f}"
            + "<extra></extra>"
        )
    )

    fig = style_chart(
        fig,
        max(height, len(chart_df) * 32 + 100)
    )

    fig.update_layout(
        showlegend=False
    )

    fig.update_xaxes(
        showgrid=True,
        gridcolor=GRID_COLOR,
        rangemode="tozero",
        range=[
            min(0, float(chart_df[x].min()) * 1.25),
            max(1, float(chart_df[x].max()) * 1.30)
        ]
    )

    fig.update_yaxes(
        showgrid=False,
        type="category",
        categoryorder="array",
        categoryarray=chart_df[y].tolist()
    )

    st.plotly_chart(

        fig,

        use_container_width=True,

        config=CHART_CONFIG
    )


# ==========================================
# DONUT CHART - MULTICOLOR
# ==========================================

def donut_chart(df, names, values, title, height=380):

    if df.empty:

        st.info("No data available.")
        return

    total = df[values].sum()

    fig = px.pie(

        df,

        names=names,
        values=values,

        title=title,

        hole=0.65,

        color_discrete_sequence=COLORS
    )

    fig.update_traces(

        textposition="inside",

        textinfo="percent",

        textfont=dict(
            size=13,
            color="#FFFFFF"
        ),

        marker=dict(

            line=dict(
                color=CHART_BACKGROUND,
                width=2
            )
        ),

        hovertemplate=(
            "%{label}<br>"
            "Value: %{value:,.2f}<br>"
            "Percentage: %{percent}"
            "<extra></extra>"
        )
    )

    fig = style_chart(fig, height)

    fig.update_layout(

        annotations=[

            dict(

                text=f"<b>{total:,.2f}</b>".replace(
                    ".00</b>", "</b>"
                ),

                x=0.5,
                y=0.5,

                font=dict(
                    size=24,
                    color="#F1F5F9"
                ),

                showarrow=False
            )
        ],

        showlegend=True,

        legend=dict(
            orientation="h",
            y=-0.08,
            x=0.5,
            xanchor="center"
        ),

        margin=dict(
            l=15,
            r=15,
            t=60,
            b=55
        )
    )

    st.plotly_chart(

        fig,

        use_container_width=True,

        config=CHART_CONFIG
    )


# ==========================================
# LINE CHART - AMBER
# ==========================================
# ==========================================
# LINE CHART - PROFESSIONAL COLORS
# ==========================================

def line_chart(df, x, y, title, height=380):

    if df.empty:
        st.info("No data available.")
        return

    # Select Color According to Metric

    if "billing" in y.lower():

        color = "#A78BFA"
        fill_color = "rgba(167,139,250,0.08)"

    else:

        color = "#60A5FA"
        fill_color = "rgba(96,165,250,0.08)"

    fig = px.line(
        df,
        x=x,
        y=y,
        title=title,
        markers=True,
        color_discrete_sequence=[color],
        labels={
            x: format_name(x),
            y: format_name(y)
        }
    )

    fig.update_traces(
        line=dict(
            width=2.5,
            color=color
        ),
        marker=dict(
            size=4,
            color=color
        ),
        fill="tozeroy",
        fillcolor=fill_color,
        hovertemplate=(
            "%{x}<br>"
            + format_name(y)
            + ": %{y:,.2f}"
            + "<extra></extra>"
        )
    )

    fig = style_chart(fig, height)

    fig.update_layout(
        hovermode="x unified",
        showlegend=False
    )

    fig.update_xaxes(
        showgrid=False,
        tickangle=0
    )

    st.plotly_chart(
        fig,
        use_container_width=True,
        config=CHART_CONFIG
    )

# ==========================================
# IDENTIFY CATEGORICAL AND NUMERIC COLUMNS
# ==========================================

def identify_columns(df):

    numeric_columns = df.select_dtypes(
        include=["number"]
    ).columns.tolist()

    categorical_columns = df.select_dtypes(
        exclude=["number"]
    ).columns.tolist()

    return categorical_columns, numeric_columns


# ==========================================
# DYNAMIC INTERACTIVE ANALYTICS
# ==========================================

def dynamic_analytics(df, title):

    if df.empty:

        st.warning("No analytics data available.")
        return

    categorical_columns, numeric_columns = (
        identify_columns(df)
    )

    if not categorical_columns or not numeric_columns:

        st.warning(
            "Required analytics columns are unavailable."
        )

        return


    # ======================================
    # INTERACTIVE FILTERS
    # ======================================

    col1, col2 = st.columns(2)

    with col1:

        category = st.selectbox(

            "Select Category",

            categorical_columns,

            format_func=format_name,

            key=f"{title}_category"
        )

    with col2:

        metric = st.selectbox(

            "Select Metric",

            numeric_columns,

            format_func=format_name,

            key=f"{title}_metric"
        )


    # ======================================
    # CATEGORY FILTER
    # ======================================

    categories = (
        df[category]
        .dropna()
        .unique()
        .tolist()
    )

    selected_categories = st.multiselect(

        "Filter Categories",

        options=categories,

        placeholder="All categories",

        key=f"{title}_filter"
    )

    filtered_df = df.copy()

    if selected_categories:

        filtered_df = filtered_df[

            filtered_df[category].isin(
                selected_categories
            )
        ]

    if filtered_df.empty:

        st.info("No data matches the selected filters.")
        return


    # ======================================
    # ANALYTICS KPI CARDS
    # ======================================

    metric_name = format_name(metric)

    is_average = metric.lower().startswith(
        ("average", "avg")
    )

    summary_value = (
        filtered_df[metric].mean()
        if is_average
        else filtered_df[metric].sum()
    )

    summary_label = (
        f"Mean {metric_name}"
        if is_average
        else metric_name
        if metric_name.startswith("Total ")
        else f"Total {metric_name}"
    )

    kpi1, kpi2, kpi3 = st.columns(3)

    with kpi1:

        st.metric(

            "Categories",

            f"{filtered_df[category].nunique():,}"
        )

    with kpi2:

        st.metric(

            summary_label,

            f"{summary_value:,.2f}"
        )

    with kpi3:

        st.metric(

            "Highest Value",

            f"{filtered_df[metric].max():,.2f}"
        )


    # ======================================
    # SORT AND LIMIT CHART DATA
    # ======================================

    chart_df = filtered_df.sort_values(

        by=metric,

        ascending=False
    ).head(15)


    # ======================================
    # INTERACTIVE CHARTS
    # ======================================

    chart1, chart2 = st.columns(2)

    with chart1:

        horizontal_chart(

            chart_df,
            category,
            metric,
            title
        )

    with chart2:

        if (
            not is_average
            and (chart_df[metric] >= 0).all()
            and chart_df[metric].sum() > 0
        ):

            donut_chart(

                chart_df,

                category,

                metric,

                "Distribution"
            )

        else:

            bar_chart(

                chart_df,

                category,

                metric,

                "Category Comparison"
            )

