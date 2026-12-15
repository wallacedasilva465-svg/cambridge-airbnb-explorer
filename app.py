"""
Name: Wallace Da Silva
Section: 2
Dataset: Airbnb Listings and Reviews (Cambridge, MA), Inside Airbnb (CC BY 4.0)
LLM used: Claude
Description: This program was built for those who are thinking about buying a condo, appartment
or single room in Cambridge, MA to rent out on Airbnb. The first section compares nightly prices
across neighborhoods. The second section is a visual map of Cambridge showing the competing listing
in a chosen price range, and highlighting those with more reviews. The third function of this app is
to estimate the yearly revenue and the percentage of nightly occupancy required to break even based on
the user's set annual costs.
"""
# Run with streamlit run app.py

#[DEPLOY]
# Link: https://cambridge-airbnb-explorer-cs230.streamlit.app/
# Files: I placed the app.py the data folder with airbnb_camb_listings.csv inside it and a requirements txt
# in a GitHub repository. The dependencies were put into the requirements txt it lists streamlit and pandas 
# since the other requirement are installed alongside Streamlit. The issue I had was that the deploy button 
# was not working in the app website at first, and to fix this I had to go into share.streamlit.io and 
# connect my GitHub account with Streamlit, I also had a problem where I was running the copy of app.py
# outside of the GitHub folder so it wasn't connecting the app.

import streamlit as st
import pandas as pd
import altair as alt
import pydeck as pdk



# ========================================================================================================
# Settings: Price Tiers for the map
# ========================================================================================================

#[DICT_DRIVEN] REVISE - replaced the AI's hard coded color setup that used if/elif with a dictionary that
# works with the map dots colors and the legend. Previously the AI wrote the same color
# function in two place, and if changed it would need to change in both places or there would be color
# mismatching. This dictionary can be read by both the dots and the legend, so they will always match.
# Original AI code (replaced):
# def price_color(price):
#     if price < 200:
#         return [255, 180, 180, 200]
#     elif price < 350:
#         return [255, 90, 95, 200]
#     else:
#         return [150, 20, 30, 200]
# st.markdown("<span style='color:#FFB4B4'>⬤</span> Under $200 &nbsp; "
#             "<span style='color:#FF5A5F'>⬤</span> $200–$349 &nbsp; "
#             "<span style='color:#96141E'>⬤</span> $350+ &nbsp; "
#             "· Bigger dot = more reviews", unsafe_allow_html=True)

PRICE_TIERS = {
    "Under $200": {"max": 200, "rgba": [255, 180, 180, 200], "hex": "#FFB4B4"},
    "$200–$349": {"max": 350, "rgba": [255, 90, 95, 200], "hex": "#FF5A5F"},
    "$350+": {"max": float("inf"), "rgba": [150, 20, 30, 200], "hex": "#96141E"},
}

def price_color(price):
    # Check the tiers in order (cheapest first) and return the first match
    for tier in PRICE_TIERS.values():
        if price < tier["max"]:
            return tier["rgba"]

# ========================================================================================================
# Data Cleaning Functions
# ========================================================================================================

#[STR_CLEAN] Identify & Explain - these two functions are here to clean the messy "license" and "name"
# text columns provided by the data .csv. The clean_license(): function uses .strip() to remove extra
# spaces and upper() makes all the strings match each other, so case different strings will be treated the
# same, it will also check for blank cells and return in their places a warning, and anything else that is
# not relevant (strings that doesn't contain "STR") will become "Other ID". The clean_name() function
# uses replace() to remove quote marks, then split() to break the text on any spaces and " ".join puts 
# them back with only a single space. Ex: "Str-001" -> "STR-001" -> "City STR license" | "Small   Table"
# Small   Table -> ['Small', 'Table'] -> Small Table

def clean_license(value):
    # Blank cells become "No license listed"
    if pd.isna(value) or str(value).strip() == "":
        return "No license listed"
    # Make the text uppercase so "Str-123" and "STR-123" match
    text = str(value).strip().upper()
    if "STR" in text:
        return "City STR license"
    return "Other ID"

def clean_name(value):
    # Remove quote marks, then split and join to fix extra spaces
    text = str(value).replace('"', '').strip()
    return " ".join(text.split())

# ========================================================================================================
# Load and clean the data
# ========================================================================================================
#[INPUT_CHECK] Augment - added a try and except when loading the data, on top of the AI's if check for
# user inputs. Now if the CSV is missing the program will print an error message instead of crashing into
# a long crash log. There are also input checks in Q1 if no neighborhoods are picked a chart will not show
# and show an error message, Q2 having the same price range ($400 - $400) will throw an error message, and
# Q3 will show an alert if the neighborhood has less than 5 listing for a room type.
try:
    df = pd.read_csv("data/airbnb_camb_listings.csv")
except FileNotFoundError:
    st.error("Couldn't find data/airbnb_camb_listings.csv. Make sure the "
             "data folder is in the same folder as app.py.")
    st.stop()

# Clean the data
df["license_status"] = df["license"].apply(clean_license)
df["name"] = df["name"].apply(clean_name)
df_priced = df.dropna(subset=["price"])

# ========================================================================================================
# Page display, title, and sidebar navigation
# ========================================================================================================
st.title("Cambridge Airbnb Explorer")

st.write("Thinking about buying a condo in Cambridge to rent out on Airbnb? "
         "This app compares nightly prices across neighborhoods, shows where "
         "the competition is, and estimates how much a listing could earn "
         "per year.")
page = st.sidebar.radio("Go to", ["1. Prices by neighborhood",
                                  "2. Map of listings",
                                  "3. Revenue estimate"])

# ========================================================================================================
# Q1: WHICH NEIGHBORHOODS CHARGE THE MOST PER NIGHT?
# Inputs: room type, neighborhoods, chart type, minimun listings
# Output: bar chart (average or median) or a box plot
# ========================================================================================================
if page == "1. Prices by neighborhood":
    st.header("1. Which neighborhoods charge the most per night?")

    # ----- User inputs -----
    room_options = ["Entire home/apt", "Private room"]
    room = st.selectbox("Room type", room_options)

    all_hoods = sorted(df_priced["neighbourhood"].unique())
    hoods = st.multiselect("Neighborhoods", all_hoods, default=all_hoods)

    chart_type = st.radio("Chart", ["Average price", "Median price",
                                "Price spread (box plot)"], horizontal=True)

    min_listings = st.slider("Only show neighborhoods with at least this many listings",
                         1, 20, 5)
    
    # ----- Filter the data -----
    if len(hoods) == 0:
        st.warning("Pick at least one neighborhood to see the chart.")
    else:
        # Two conditions: chosen neighborhoods AND chosen room type
        filtered = df_priced[(df_priced["neighbourhood"].isin(hoods)) &
                         (df_priced["room_type"] == room)]

        # Count listings per neighborhood, keep only those with enough
        # since those with a small amount could provide a misleading value.
        counts = filtered["neighbourhood"].value_counts()
        keep = counts[counts >= min_listings].index
        filtered = filtered[filtered["neighbourhood"].isin(keep)]

        if filtered.empty:
            st.info("No neighborhoods have enough listings. Try lowering the slider.")
        else:
            # ----- Chart Option A: box plot of the price spread -----
            if chart_type == "Price spread (box plot)":
                # Sort neighborhoods from highest to lowest median price
                order = list(filtered.groupby("neighbourhood")["price"].median()
                             .sort_values(ascending=False).index)
                chart = alt.Chart(filtered).mark_boxplot(
                    extent=1.5, outliers=False, color="#FF5A5F", size=18
                ).encode(
                    x=alt.X("price:Q", title="Price per night ($)",
                            axis=alt.Axis(format="$,.0f")),
                    y=alt.Y("neighbourhood:N", title="Neighborhood",
                            sort=order),
                ).properties(title=f"Nightly Price Range: {room}", height=420)
            # ----- Chart Option B: bar chart of the average or median -----
            else:
                stat = "mean" if chart_type == "Average price" else "median"
                values = filtered.groupby("neighbourhood")["price"].agg(stat).reset_index()
                
                # Adds the listing count label to each bar
                values["listings"] = values["neighbourhood"].map(counts)
                values["label"] = values.apply(
                    lambda r: f"${r['price']:,.0f} ({r['listings']} listings)", axis=1)

                bars = alt.Chart(values).mark_bar(color="#FF5A5F").encode(
                    x=alt.X("price:Q", title=f"{chart_type} per night ($)",
                            axis=alt.Axis(format="$,.0f"),
                            scale=alt.Scale(domain=[0, values["price"].max() * 1.35])),
                    y=alt.Y("neighbourhood:N", title="Neighborhood", sort="-x",
                            axis=alt.Axis(labelLimit=0)),
                    tooltip=[alt.Tooltip("neighbourhood:N", title="Neighborhood"),
                             alt.Tooltip("price:Q", title=chart_type, format="$,.0f"),
                             alt.Tooltip("listings:Q", title="Listings")],
                )
                # Texr labels placed just to the right of each bar
                labels = bars.mark_text(align="left", dx=4, color="#808495").encode(text="label:N")
                chart = (bars + labels).properties(
                    title=f"{chart_type} per Night: {room}", height=420)

            st.altair_chart(chart)

            st.caption("Prices are the hosts' asking prices, not what guests actually "
                    "paid. Averages can be pulled up by a few very expensive listings; "
                    "the median shows the typical listing.")

# ========================================================================================================
# Q2: WHERE ARE LISTINGS IN MY PRICE RANGE?
# Inputs: room type, price range
# Output: a PyDeck map (color = price amount, size = amount of reviews)
# ========================================================================================================
elif page == "2. Map of listings":
    st.header("2. Where are listings in my price range?")

    # ----- User Inputs -----
    map_room = st.selectbox("Room type", ["Entire home/apt", "Private room"],
                            key="map_room")
    low, high = st.slider("Nightly price range ($)", 0, 1500, (100, 400), step=25)
    # ----- Filter the data -----
    if low == high:
        st.warning("The low and high prices are the same. Widen the range.")
    else:
        # Three conditions: room type AND price at least low AND at most high
        map_df = df_priced[(df_priced["room_type"] == map_room) &
                           (df_priced["price"] >= low) &
                           (df_priced["price"] <= high)].copy()

        if map_df.empty:
            st.info("No listings in that price range. Try widening it.")
        else:
            map_df["price_label"] = map_df["price"].apply(lambda p: f"${p:,.0f}")

            # color each listing by price tier (light = cheaper, dark = pricier)
            def price_color(price):
                if price < 200:
                    return [255, 180, 180, 200]
                elif price < 350:
                    return [255, 90, 95, 200]
                else:
                    return [150, 20, 30, 200]

            map_df["color"] = map_df["price"].apply(price_color)
            # bigger dot = more reviews, capped at 200 so a few listings don't take over
            map_df["radius"] = 25 + map_df["number_of_reviews"].clip(upper=200) * 0.4

            # ----- Summary of numbers above the map -----
            col1, col2 = st.columns(2)
            col1.metric("Competing listings", len(map_df))
            col2.metric("Median price", f"${map_df['price'].median():,.0f}")

            # ------ Build the map -----
            layer = pdk.Layer(
                "ScatterplotLayer",
                data=map_df,
                get_position=["longitude", "latitude"],
                get_fill_color="color",
                get_radius="radius",
                pickable=True,
                stroked=True,
                get_line_color=[255, 255, 255, 120],
                line_width_min_pixels=1,
            )
            # Center the map on the average location of the matching listings
            view = pdk.ViewState(latitude=map_df["latitude"].mean(),
                                 longitude=map_df["longitude"].mean(),
                                 zoom=12.5)
            tooltip = {"html": "<b>{name}</b><br/>Price: {price_label}/night"
                               "<br/>Reviews: {number_of_reviews}"
                               "<br/>{neighbourhood}"}
            # No map style set so Streamlit can pick a map that matches the user theme
            st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view,
                                     tooltip=tooltip, map_style=None))

            # Legend built from PRICE_TIERS, so it always matches the dot colors
            legend = " &nbsp; ".join(
                f"<span style='color:{tier['hex']}'>⬤</span> {label}"
                for label, tier in PRICE_TIERS.items())
            st.markdown(legend + " &nbsp; · Bigger dot = more reviews",
                        unsafe_allow_html=True)

            st.caption("Hover over a dot to see the listing. Lots of dots close "
                       "together means more competition. A few listings cost "
                       "over $1,500/night and are left off this slider.")

# ========================================================================================================
# Q3: HOW MUCH COULD A LISTING EARN PER YEAR?
# Inputs: neighborhood, percent of nights booked, yearly costs
# Output: line chart, break even messages, summary table
# ========================================================================================================
elif page == "3. Revenue estimate":
    st.header("3. How much could a listing earn per year?")
    # ---- User Inputs ----
    rev_hood = st.selectbox("Neighborhood", sorted(df_priced["neighbourhood"].unique()))
    # Kept a range of 10% TO 95% since 0% would be always $0 and $100 would be unrealistic
    occupancy = st.slider("Percent of nights booked", 10, 95, 60, step=5)
    # Investor's yearly costs (mortgage, taxes, condo fees, cleaning)
    costs = st.number_input("Your yearly costs ($)", min_value=0,
                            max_value=300000, value=60000, step=5000)
    # ----- Filter and summarize ----
    hood_df = df_priced[(df_priced["neighbourhood"] == rev_hood) &
                        (df_priced["room_type"].isin(["Entire home/apt", "Private room"]))]

    if hood_df.empty:
        st.info("No priced listings in this neighborhood.")
    else:
        # Line chart: revenue at every occupancy level, one line per room type
        summary = hood_df.groupby("room_type")["price"].agg(["count", "median"])
        summary["yearly_revenue"] = summary["median"] * 365 * occupancy / 100

        # ----- Build the data for the line chart -----
        rows = []
        for room_type, row in summary.iterrows():
            series = f"{room_type} (median ${row['median']:,.0f}/night)"
            for pct in range(0, 101, 5):
                rows.append({"Booked": pct, "Revenue": row["median"] * 365 * pct / 100,
                             "Series": series})
        cost_series = f"Your yearly costs (${costs:,})"
        rows.append({"Booked": 0, "Revenue": costs, "Series": cost_series})
        rows.append({"Booked": 100, "Revenue": costs, "Series": cost_series})
        lines_df = pd.DataFrame(rows)
        # Match each line to a color and a line style
        series_names = list(lines_df["Series"].unique())
        palette = {"Entire home/apt": "#FF5A5F", "Private room": "#00A699"}
        
        #[LIST_COMP] Identify & Explain - These two list comprehensions give every line in
        # the chart it own color and line style, and in the order of the series_names series_colors:
        # name.split(" (")[0] cuts the label down to the room type, then palette.get() look up its
        # color whatever falls outside the palette it gets the gray. the series_dashes sets the cost
        # line as a dashed line. Ex. "Private room (average $200/night)" -> "Private Room" -> "#00A699"
        
        series_colors = [palette.get(name.split(" (")[0], "#808495") for name in series_names]
        series_dashes = [[6, 4] if name == cost_series else [1, 0] for name in series_names]
        # ----- Draw the chart: lines + arker at chosen % + dots -----
        lines = alt.Chart(lines_df).mark_line(strokeWidth=2.5).encode(
            x=alt.X("Booked:Q", title="Percent of nights booked (%)"),
            y=alt.Y("Revenue:Q", title="Yearly revenue ($)", axis=alt.Axis(format="$~s")),
            color=alt.Color("Series:N", title=None,
                            scale=alt.Scale(domain=series_names, range=series_colors),
                            legend=alt.Legend(orient="top", direction="vertical", labelLimit=0)),
            strokeDash=alt.StrokeDash("Series:N", scale=alt.Scale(domain=series_names,
                                      range=series_dashes), legend=None),
        )
        # Dots show the revenue at the occupacy chosen
        current = lines_df[(lines_df["Booked"] == occupancy) &
                           (lines_df["Series"] != cost_series)]
        dots = alt.Chart(current).mark_point(size=90, filled=True, opacity=1).encode(
            x="Booked:Q", y="Revenue:Q",
            color=alt.Color("Series:N", scale=alt.Scale(domain=series_names,
                            range=series_colors), legend=None),
            tooltip=[alt.Tooltip("Series:N", title="Room type"),
                     alt.Tooltip("Revenue:Q", title="Est. revenue", format="$,.0f")],
        )
        # Vertical dashed line at the chose occupacy
        marker = alt.Chart(pd.DataFrame({"Booked": [occupancy]})).mark_rule(
            color="gray", strokeDash=[3, 3]).encode(x="Booked:Q")

        chart = (lines + marker + dots).properties(
            title=f"Estimated Yearly Revenue in {rev_hood}", height=380)
        st.altair_chart(chart)

        # Break even occupancy for each room type
        for room_type, row in summary.iterrows():
            break_even = costs / (row["median"] * 365) * 100
            if break_even > 100:
                st.warning(f"{room_type}: even fully booked, it wouldn't cover "
                           f"${costs:,}/year.")
            else:
                st.success(f"{room_type}: needs about {break_even:.0f}% of nights "
                           f"booked to break even.")

        # Table at the chosen occupancy
        table = summary.reset_index()
        table.columns = ["Room type", "Listings", "Median price/night",
                         "Est. yearly revenue"]
        table["Median price/night"] = table["Median price/night"].apply(lambda p: f"${p:,.0f}")
        table["Est. yearly revenue"] = table["Est. yearly revenue"].apply(lambda r: f"${r:,.0f}")
        st.dataframe(table, hide_index=True)
        # Warning when a median has very few listings as its base
        if (summary["count"] < 5).any():
            st.warning("Some room types here have fewer than 5 listings, so "
                       "their estimate is not very reliable.")

        st.caption("Estimate = median nightly price x 365 x percent booked. "
                   "Break-even = your costs ÷ (median price x 365). It ignores "
                   "cleaning fees, Airbnb's host fee and seasonal price changes, "
                   "so treat it as gross revenue.") 