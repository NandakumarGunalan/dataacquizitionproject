import requests
import os
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from io import BytesIO

api_server_url = os.getenv("API_SERVICE_URL")


def load_mortality_data():
    mortality_r = requests.get(f"{api_server_url}/get_mortality")
    df = pd.read_csv(BytesIO(mortality_r.content))

    df_2023 = df[df["YEAR"] == 2023].copy()

    master_r = requests.get(f"{api_server_url}/get_master")
    state_df = pd.read_csv(BytesIO(master_r.content))

    invalid_values = [-888888888, "-888888888", "#99999", ""]
    for col in state_df.columns:
        if col not in ["state_name", "state_fips", "has_programs"]:
            state_df[col] = state_df[col].replace(invalid_values, pd.NA)
            state_df[col] = state_df[col].replace("", pd.NA)

    # State abbreviation to full name mapping
    state_mapping = [
        ("AL", "Alabama"),
        ("AK", "Alaska"),
        ("AZ", "Arizona"),
        ("AR", "Arkansas"),
        ("CA", "California"),
        ("CO", "Colorado"),
        ("CT", "Connecticut"),
        ("DE", "Delaware"),
        ("FL", "Florida"),
        ("GA", "Georgia"),
        ("HI", "Hawaii"),
        ("ID", "Idaho"),
        ("IL", "Illinois"),
        ("IN", "Indiana"),
        ("IA", "Iowa"),
        ("KS", "Kansas"),
        ("KY", "Kentucky"),
        ("LA", "Louisiana"),
        ("ME", "Maine"),
        ("MD", "Maryland"),
        ("MA", "Massachusetts"),
        ("MI", "Michigan"),
        ("MN", "Minnesota"),
        ("MS", "Mississippi"),
        ("MO", "Missouri"),
        ("MT", "Montana"),
        ("NE", "Nebraska"),
        ("NV", "Nevada"),
        ("NH", "New Hampshire"),
        ("NJ", "New Jersey"),
        ("NM", "New Mexico"),
        ("NY", "New York"),
        ("NC", "North Carolina"),
        ("ND", "North Dakota"),
        ("OH", "Ohio"),
        ("OK", "Oklahoma"),
        ("OR", "Oregon"),
        ("PA", "Pennsylvania"),
        ("RI", "Rhode Island"),
        ("SC", "South Carolina"),
        ("SD", "South Dakota"),
        ("TN", "Tennessee"),
        ("TX", "Texas"),
        ("UT", "Utah"),
        ("VT", "Vermont"),
        ("VA", "Virginia"),
        ("WA", "Washington"),
        ("WV", "West Virginia"),
        ("WI", "Wisconsin"),
        ("WY", "Wyoming"),
    ]

    state_name_dict = dict(state_mapping)

    df_2023.loc[df_2023["STATE"] == "District of Columbia", "STATE"] = "DC"
    df_2023["state_name"] = df_2023["STATE"].map(state_name_dict)
    df_2023.loc[df_2023["STATE"] == "DC", "state_name"] = "District of Columbia"
    df_2023["state_abbrev"] = df_2023["STATE"]

    if not state_df.empty:
        df_2023 = df_2023.merge(state_df, on="state_name", how="left")

    df_2023["death_rate"] = df_2023["RATE"].apply(lambda x: f"{x:.1f} per 100,000")
    df_2023["deaths"] = df_2023["DEATHS"].apply(lambda x: f"{x:,} deaths")
    df_2023 = format_additional_data(df_2023)

    return df_2023


def build_hover_data(df_data):
    df_data["national_ranking"] = (
        df_data["RATE"].rank(method="min", ascending=False).astype(int)
    )

    return {"death_rate": True, "deaths": True, "rate_category": False}


def format_additional_data(df_data):
    """Generalized function to format data columns with appropriate suffixes and formatting"""

    formatting_rules = [
        ("median_income", "Household Income (Median)", "currency", 0),
        ("poverty_rate", "Population Below Poverty Line", "percent", 1),
        ("uninsured_rate", "Adults Without Health Insurance", "percent", 1),
        ("%_hs_or_less", "Adults with High School Education or Less", "percent", 1),
        ("support_groups_count", "Alzheimer Support Groups Available", "count", 0),
        ("education_count", "Alzheimer Education Programs", "count", 0),
        ("total_programs", "Total Alzheimer Programs & Services", "count", 0),
        ("scd_prevalence", "Adults Reporting Memory/Thinking Problems", "percent", 1),
        ("scd_interfered", "Memory Problems Affecting Daily Life", "percent", 1),
        ("caregiver_prevalence", "Adults Providing Unpaid Care", "percent", 1),
        ("caregiver_hours", "Average Weekly Caregiving Hours", "hours", 1),
        ("no_doctor_due_to_cost", "Avoided Doctor Due to Cost", "percent", 1),
        (
            "has_personal_doctor",
            "Adults with Personal Healthcare Provider",
            "percent",
            1,
        ),
    ]

    def apply_format(value, format_type, decimal_places):
        """Apply formatting based on type"""
        if pd.notna(value):
            if format_type == "currency":
                return f"${value:,.{decimal_places}f}"
            elif format_type == "percent":
                return f"{value:.{decimal_places}f}%"
            elif format_type == "count":
                return f"{value:.{decimal_places}f}"
            elif format_type == "hours":
                return f"{value:.{decimal_places}f} hrs"
        return None

    for source_col, display_name, format_type, decimal_places in formatting_rules:
        if source_col in df_data.columns:
            df_data[display_name] = df_data[source_col].apply(
                lambda x: apply_format(x, format_type, decimal_places)
            )

    return df_data


data = load_mortality_data()

st.set_page_config(
    page_title="Alzheimer's Disease Mortality ",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f2937;
        margin-bottom: 1rem;
        text-align: center;
    }
    .sub-header {
        font-size: 1.5rem;
        color: #374151;
        margin-bottom: 0.5rem;
    }
    .key-points {
        background-color: #f0f9ff;
        padding: 1.5rem;
        border-left: 4px solid #2563eb;
        margin: 1rem 0;
        border-radius: 4px;
    }
    .metric-card {
        background-color: #ffffff;
        padding: 1.5rem;
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        margin: 1rem 0;
        line-height: 1.6;
    }
    .metric-card h4 {
        margin-top: 1.5rem !important;
        margin-bottom: 0.8rem !important;
        color: #1f2937;
        font-weight: 600;
        border-bottom: 2px solid #e5e7eb;
        padding-bottom: 0.5rem;
    }
    .metric-card ul {
        list-style: none;
        padding: 0;
        margin: 0;
    }
    .metric-card li {
        padding: 0.3rem 0;
        border-bottom: 1px solid #f3f4f6;
        font-size: 0.95rem;
    }
    .metric-card li:last-child {
        border-bottom: none;
    }
    .map-subtitle {
        text-align: center;
        font-size: 14px;
        color: #666;
        margin-top: -10px;
        font-weight: bold;
    }
</style>
""",
    unsafe_allow_html=True,
)

st.markdown(
    '<h1 class="main-header"> Alzheimer’s Disease: Understanding Its Impact</h1>',
    unsafe_allow_html=True,
)

st.markdown(
    """
<div style="text-align: center; margin: 30px auto 50px auto; padding: 20px 60px; max-width: 1000px; font-size: 18px; line-height: 1.7; color: #2d3748; background-color: #f8fafc; border-radius: 10px; border-left: 4px solid #4299e1;">
Alzheimer's disease is a progressive brain disorder that slowly destroys memory, thinking skills, and the ability to perform daily tasks. It is the most common cause of dementia among older adults. In the United States, over six million people are currently living with Alzheimer's, and this number is expected to rise as the population ages. The disease places a heavy emotional and financial burden on families and caregivers, costing the U.S. economy hundreds of billions of dollars each year. Research continues to focus on early detection and new treatments to slow its progression.
</div>
""",
    unsafe_allow_html=True,
)


col1, col2 = st.columns([2, 1.5])

with col1:
    st.markdown('<h2 class="sub-header">Mortality rates</h2>', unsafe_allow_html=True)

    if not data.empty:

        def categorize_rate(rate):
            if rate < 17.68:
                return "7.6 - < 17.68"
            elif rate < 27.76:
                return "17.68 - < 27.76"
            elif rate < 37.84:
                return "27.76 - < 37.84"
            elif rate < 47.92:
                return "37.84 - < 47.92"
            else:
                return "47.92 - < 58"

        data["rate_category"] = data["RATE"].apply(categorize_rate)

        color_discrete_map = {
            "7.6 - < 17.68": "#dbeafe",
            "17.68 - < 27.76": "#93c5fd",
            "27.76 - < 37.84": "#3b82f6",
            "37.84 - < 47.92": "#1d4ed8",
            "47.92 - < 58": "#1e3a8a",
        }

        fig = px.choropleth(
            data,
            locations="state_abbrev",
            locationmode="USA-states",
            color="rate_category",
            hover_name="state_name",
            hover_data=build_hover_data(data),
            scope="usa",
            color_discrete_map=color_discrete_map,
            category_orders={
                "rate_category": [
                    "7.6 - < 17.68",
                    "17.68 - < 27.76",
                    "27.76 - < 37.84",
                    "37.84 - < 47.92",
                    "47.92 - < 58",
                ]
            },
            title="",
            labels={"death_rate": "Death Rate", "deaths": "Deaths"},
        )

        fig.add_trace(
            go.Scattergeo(
                locations=data["state_abbrev"],
                locationmode="USA-states",
                text=data["state_abbrev"],  # Or any other column for text
                mode="text",
                textfont=dict(family="sans serif", size=10, color="black"),
                showlegend=False,
                hoverinfo="skip",
            )
        )

        state_centers = {
            "AL": (-86.8, 32.8),
            "AK": (-150.0, 63.0),
            "AZ": (-111.9, 34.2),
            "AR": (-92.4, 34.9),
            "CA": (-119.4, 36.8),
            "CO": (-105.5, 39.2),
            "CT": (-72.7, 41.6),
            "DE": (-75.5, 39.3),
            "FL": (-81.8, 27.8),
            "GA": (-83.4, 32.7),
            "HI": (-157.8, 21.3),
            "ID": (-114.7, 44.3),
            "IL": (-89.4, 40.1),
            "IN": (-86.3, 39.8),
            "IA": (-93.5, 42.0),
            "KS": (-98.4, 38.5),
            "KY": (-84.9, 37.5),
            "LA": (-91.8, 31.2),
            "ME": (-69.2, 45.3),
            "MD": (-76.8, 39.1),
            "MA": (-71.5, 42.2),
            "MI": (-84.5, 44.3),
            "MN": (-94.7, 46.4),
            "MS": (-89.7, 32.8),
            "MO": (-92.2, 38.4),
            "MT": (-110.4, 47.1),
            "NE": (-99.9, 41.5),
            "NV": (-117.0, 39.8),
            "NH": (-71.5, 43.9),
            "NJ": (-74.5, 40.3),
            "NM": (-106.2, 34.8),
            "NY": (-75.5, 43.0),
            "NC": (-79.0, 35.5),
            "ND": (-100.3, 47.5),
            "OH": (-82.8, 40.2),
            "OK": (-97.5, 35.5),
            "OR": (-120.5, 44.0),
            "PA": (-77.8, 40.8),
            "RI": (-71.5, 41.7),
            "SC": (-80.9, 33.8),
            "SD": (-100.3, 44.3),
            "TN": (-86.6, 35.7),
            "TX": (-99.0, 31.5),
            "UT": (-111.5, 39.3),
            "VT": (-72.6, 44.0),
            "VA": (-78.2, 37.7),
            "WA": (-120.7, 47.4),
            "WV": (-80.9, 38.6),
            "WI": (-89.6, 44.3),
            "WY": (-107.3, 43.0),
            "DC": (-77.0, 38.9),
        }

        fig.update_layout(
            height=950,
            font_family="Arial, sans-serif",
            plot_bgcolor="white",
            paper_bgcolor="white",
            geo=dict(
                showframe=False,
                showcoastlines=True,
                coastlinecolor="white",
                projection_type="albers usa",
                bgcolor="white",
                showlakes=False,
                showrivers=False,
                showsubunits=True,
                subunitcolor="white",
                subunitwidth=1,
            ),
            legend=dict(
                title=dict(
                    text="<b>Deaths per 100,000</b><br>"
                    + "<span style='font-size:10px;'></span>",
                    font=dict(size=14, color="#1f2937", family="Arial"),
                ),
                font=dict(size=11, color="#1f2937", family="Arial"),
                bgcolor="rgba(255,255,255,0.9)",
                bordercolor="#e5e7eb",
                borderwidth=1,
                x=-0.15,
                y=0.4,
                xanchor="left",
                yanchor="middle",
            ),
            margin=dict(l=150, r=0, t=20, b=0),
            dragmode=False,
            showlegend=True,
        )

        fig.update_xaxes(visible=False, showgrid=False, zeroline=False)
        fig.update_yaxes(visible=False, showgrid=False, zeroline=False)

        st.plotly_chart(fig, use_container_width=True)

        st.markdown(
            '<p class="map-subtitle">Alzheimer\'s disease deaths per 100,000 total '
            "population </p>",
            unsafe_allow_html=True,
        )

        # Add helpful resources information
        st.markdown(
            """
        <div style="background-color: #f0f9ff; padding: 20px; margin: 20px 0; border-radius: 10px; border-left: 4px solid #3b82f6;">
            <h4 style="color: #1e40af; margin-bottom: 15px; font-size: 18px;"> Finding Alzheimer's Support Groups</h4>
            <p style="color: #374151; line-height: 1.6; margin-bottom: 15px;">
                To find Alzheimer's help groups, use the Alzheimer's Association Community Resource Finder and call their 24/7 Helpline at <strong>800.272.3900</strong> to locate in-person and virtual groups in your area, or for general support and resources for people with dementia and their families.
            </p>
            <p style="color: #1e40af; font-weight: 600; margin-bottom: 10px;">Find groups by state using the Alzheimer's Association:</p>
            <ul style="color: #374151; line-height: 1.6; margin-left: 20px;">
                <li style="margin-bottom: 8px;">
                    Visit the <a href="https://www.alz.org/help-support/resources/care-finder" target="_blank" style="color: #2563eb; text-decoration: none; font-weight: 500;">Community Resource Finder</a>: This is a comprehensive database of local programs and services, including support groups for individuals with Alzheimer's and dementia, and their caregivers.
                </li>
                <li style="margin-bottom: 8px;">
                    Call the <a href="https://www.alz.org/help-support/resources/helpline" target="_blank" style="color: #2563eb; text-decoration: none; font-weight: 500;">Alzheimer's Association Helpline</a>: The 24/7 Helpline at <strong>800.272.3900</strong> provides personalized support, information, and referrals to groups in your specific region.
                </li>
                <li style="margin-bottom: 8px;">
                    Use the <a href="https://www.alz.org/chapter-search" target="_blank" style="color: #2563eb; text-decoration: none; font-weight: 500;">events finder</a>: Go to the Alzheimer's Association events finder page or your local chapter's website to view a schedule of upcoming support and engagement programs.
                </li>
            </ul>
        </div>
        """,
            unsafe_allow_html=True,
        )
    else:
        st.error("No data available to display")


def display_detailed_state_info(state_data, total_states):
    """Display detailed state information including all available metrics"""
    st.markdown(
        f'<h2 style="color: #1e40af; font-size: 24px; font-weight: bold; margin-bottom: 15px;">'
        f'{state_data["state_name"]} ({state_data["state_abbrev"]})</h2>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<h4 style="color: #1f2937; margin: 1rem 0 0.5rem 0; font-weight: 600;">'
        " 2023 Mortality Data</h4>",
        unsafe_allow_html=True,
    )
    st.write(f"• Death Rate: {state_data['death_rate']}")
    st.write(f"• Total Deaths: {state_data['deaths']}")
    st.write(
        f"• National Ranking: #{state_data['national_ranking']} out of {total_states} states"
    )

    st.markdown(
        '<h4 style="color: #1f2937; margin: 1rem 0 0.5rem 0; font-weight: 600;">'
        "Demographics & Health</h4>",
        unsafe_allow_html=True,
    )

    if pd.notna(state_data.get("Household Income (Median)")):
        st.write(
            f"• Household Income (Median): {state_data['Household Income (Median)']}"
        )
    if pd.notna(state_data.get("Population Below Poverty Line")):
        st.write(
            f"• Population Below Poverty Line: {state_data['Population Below Poverty Line']}"
        )
    if pd.notna(state_data.get("Adults Without Health Insurance")):
        st.write(
            f"• Adults Without Health Insurance: {state_data['Adults Without Health Insurance']}"
        )
    if pd.notna(state_data.get("Adults with High School Education or Less")):
        st.write(
            f"• Adults with High School Education or Less: {state_data['Adults with High School Education or Less']}"
        )

    st.markdown(
        '<h4 style="color: #1f2937; margin: 1rem 0 0.5rem 0; font-weight: 600;">'
        " Alzheimer's Programs & Services</h4>",
        unsafe_allow_html=True,
    )

    if pd.notna(state_data.get("Alzheimer Support Groups Available")):
        st.write(
            f"• Support Groups Available: {state_data['Alzheimer Support Groups Available']}"
        )
    if pd.notna(state_data.get("Alzheimer Education Programs")):
        st.write(f"• Education Programs: {state_data['Alzheimer Education Programs']}")
    if pd.notna(state_data.get("Total Alzheimer Programs & Services")):
        st.write(
            f"• Total Programs & Services: {state_data['Total Alzheimer Programs & Services']}"
        )

    st.markdown(
        '<h4 style="color: #1f2937; margin: 1rem 0 0.5rem 0; font-weight: 600;">'
        " Cognitive Health & Caregiving</h4>",
        unsafe_allow_html=True,
    )

    if pd.notna(state_data.get("Adults Reporting Memory/Thinking Problems")):
        st.write(
            f"• Adults Reporting Memory/Thinking Problems: {state_data['Adults Reporting Memory/Thinking Problems']}"
        )
    if pd.notna(state_data.get("Memory Problems Affecting Daily Life")):
        st.write(
            f"• Memory Problems Affecting Daily Life: {state_data['Memory Problems Affecting Daily Life']}"
        )
    if pd.notna(state_data.get("Adults Providing Unpaid Care")):
        st.write(
            f"• Adults Providing Unpaid Care: {state_data['Adults Providing Unpaid Care']}"
        )
    if pd.notna(state_data.get("Average Weekly Caregiving Hours")):
        st.write(
            f"• Average Weekly Caregiving Hours: {state_data['Average Weekly Caregiving Hours']}"
        )
    if pd.notna(state_data.get("Avoided Doctor Due to Cost")):
        st.write(
            f"• Avoided Doctor Due to Cost: {state_data['Avoided Doctor Due to Cost']}"
        )
    if pd.notna(state_data.get("Adults with Personal Healthcare Provider")):
        st.write(
            f"• Adults with Personal Healthcare Provider: {state_data['Adults with Personal Healthcare Provider']}"
        )

    st.markdown("</div>", unsafe_allow_html=True)


with col2:
    if not data.empty:
        # Calculate statistics first
        highest_rate = data["RATE"].max()
        highest_state = data.loc[data["RATE"].idxmax(), "state_name"]
        lowest_rate = data["RATE"].min()
        lowest_state = data.loc[data["RATE"].idxmin(), "state_name"]
        national_avg = data["RATE"].mean()
        total_deaths = data["DEATHS"].sum()

        # Display National Statistics first
        statistics_html = f"""
        <div style="background: linear-gradient(135deg, #dbeafe 0%, #93c5fd 100%); padding: 20px; border-radius: 15px; margin: 20px 0; box-shadow: 0 4px 15px rgba(59, 130, 246, 0.2); border: 1px solid #bfdbfe;">
            <h3 style="color: #1e3a8a; text-align: center; margin-bottom: 15px; font-size: 20px; font-weight: 600;"> 2023 National Statistics</h3>
            <div style="color: #1e40af; font-size: 14px; line-height: 1.8;">
                <div style="margin-bottom: 8px;">
                    <span style="font-weight: 500;">• Highest Rate:</span>
                    <span style="font-weight: 700;"> {highest_rate:.1f} per 100,000</span>
                    <span style="font-style: italic;"> ({highest_state})</span>
                </div>
                <div style="margin-bottom: 8px;">
                    <span style="font-weight: 500;">• Lowest Rate:</span>
                    <span style="font-weight: 700;"> {lowest_rate:.1f} per 100,000</span>
                    <span style="font-style: italic;"> ({lowest_state})</span>
                </div>
                <div style="margin-bottom: 8px;">
                    <span style="font-weight: 500;">• National Average:</span>
                    <span style="font-weight: 700;"> {national_avg:.1f} per 100,000</span>
                </div>
                <div>
                    <span style="font-weight: 500;">• Total Deaths:</span>
                    <span style="font-weight: 700;"> {total_deaths:,}</span>
                </div>
            </div>
        </div>
        """
        st.markdown(statistics_html, unsafe_allow_html=True)

        # Then State Information section
        st.markdown("---")
        st.markdown(
            '<h3 class="sub-header">State Information</h3>', unsafe_allow_html=True
        )

        state_options = ["Select a state..."] + sorted(data["state_name"].tolist())
        selected_state = st.selectbox(
            "Choose a state for detailed information:", options=state_options
        )

        if selected_state != "Select a state...":
            state_data = data[data["state_name"] == selected_state].iloc[0]
            display_detailed_state_info(state_data, len(data))
    else:
        st.error("No data available")
