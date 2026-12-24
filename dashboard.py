from pathlib import Path

import pandas as pd
from flask import Flask, jsonify, render_template

app = Flask(__name__)

# ==========================================
# 1. READ DATASET
# ==========================================

BASE_DIR = Path(__file__).resolve().parent
FILE_PATH = BASE_DIR / "dataset" / "Monthly_Food_Retail_Prices.csv"

df = pd.read_csv(FILE_PATH)

print("Dataset shape:", df.shape)
print("Column names:", df.columns.tolist())
print(df.head())


# ==========================================
# 2. DATA PREPARATION
# ==========================================

# Normalize column names
df.columns = (
    df.columns.str.strip()
    .str.lower()
    .str.replace(r"[^a-z0-9]+", "_", regex=True)
    .str.strip("_")
)

def find_column(names):
    return next((name for name in names if name in df.columns), None)

date_col = find_column(["date", "month", "observation_date"])
food_col = find_column(["commodity", "food", "commodity_name", "food_item"])
price_col = find_column(["price", "retail_price", "average_price"])

if not all([date_col, food_col, price_col]):
    raise ValueError(
        f"Check the CSV layout. Available columns: {df.columns.tolist()}"
    )

df = df.rename(columns={
    date_col: "Date",
    food_col: "Food",
    price_col: "Price"
})

df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
df["Food"] = df["Food"].astype("string").str.strip()

df["Price"] = pd.to_numeric(
    df["Price"].astype("string").str.replace(",", "", regex=False),
    errors="coerce"
)

df = df.dropna(subset=["Date", "Food", "Price"])
df = df[(df["Food"] != "") & (df["Price"] > 0)]

if df.empty:
    raise ValueError("No valid records remain after cleaning.")

df["Month"] = df["Date"].dt.to_period("M").astype(str)
df["Year"] = df["Date"].dt.year

df = df.sort_values("Date")


# ==========================================
# 3. GROUP DATA
# ==========================================

# Monthly average price for each commodity
group_data = (
    df.groupby(["Month", "Food"], as_index=False)
      .agg(
          Price=("Price", "mean"),
          Records=("Price", "count")
      )
      .sort_values(["Food", "Month"])
)

# Match the exact previous month and previous year.
# This avoids incorrect changes when months are missing.
group_data["Period"] = pd.PeriodIndex(
    group_data["Month"], freq="M"
)

for lag, output in [(1, "MoM_Change"), (12, "YoY_Change")]:
    previous = group_data[["Food", "Period", "Price"]].copy()
    previous["Period"] = previous["Period"] + lag
    previous = previous.rename(columns={"Price": "Previous_Price"})

    group_data = group_data.merge(
        previous,
        on=["Food", "Period"],
        how="left",
        validate="one_to_one"
    )

    group_data[output] = (
        (group_data["Price"] / group_data["Previous_Price"] - 1) * 100
    )
    group_data = group_data.drop(columns=["Previous_Price"])

group_data = group_data.drop(columns=["Period"])
group_data = group_data.sort_values(["Month", "Food"])


# ==========================================
# 4. KPI CALCULATION
# ==========================================

latest_month = group_data["Month"].max()

latest = group_data[
    group_data["Month"] == latest_month
].copy()

valid_yoy = latest.dropna(subset=["YoY_Change"])

def rounded_or_none(value):
    return None if pd.isna(value) else round(float(value), 2)

kpi = {
    "total_foods": int(group_data["Food"].nunique()),
    "latest_month": latest_month,
    "total_records": int(len(df)),
    "average_price": rounded_or_none(latest["Price"].mean()),
    "highest_price": rounded_or_none(latest["Price"].max()),
    "lowest_price": rounded_or_none(latest["Price"].min()),
    "average_yoy_change": rounded_or_none(valid_yoy["YoY_Change"].mean()),
    "yoy_commodities": int(len(valid_yoy)),
    "highest_yoy_food": (
        str(valid_yoy.loc[valid_yoy["YoY_Change"].idxmax(), "Food"])
        if not valid_yoy.empty else None
    ),
    "highest_yoy_change": (
        rounded_or_none(valid_yoy["YoY_Change"].max())
        if not valid_yoy.empty else None
    )
}


# ==========================================
# 5. SCATTER DATA
# ==========================================

# Each point represents one commodity in one month.
scatter_data = group_data[
    ["Month", "Food", "Price", "YoY_Change"]
].copy()

# Round only after calculating percentage changes
for col in ["Price", "MoM_Change", "YoY_Change"]:
    group_data[col] = group_data[col].round(2)

scatter_data = scatter_data.round(2)


# ==========================================
# 6. JSON DATA HELPER
# ==========================================

def records(frame):
    # Convert missing values to JSON null, not NaN.
    return (
        frame.astype(object)
             .where(pd.notna(frame), None)
             .to_dict(orient="records")
    )


# ==========================================
# 7. DASHBOARD PAGE
# ==========================================

@app.route("/")
def dashboard():
    return render_template("dashboard.html")


# ==========================================
# 8. DASHBOARD DATA
# ==========================================

@app.route("/api/dashboard")
def dashboard_data():
    return jsonify({
        "kpi": kpi,
        "group_data": records(group_data),
        "scatter_data": records(scatter_data),
        "latest_data": records(latest.round(2)),
        "foods": sorted(group_data["Food"].unique().tolist()),
        "months": sorted(group_data["Month"].unique().tolist())
    })


# ==========================================
# 9. INDIVIDUAL API ROUTES
# ==========================================

@app.route("/api/summary")
def summary():
    return jsonify(kpi)


@app.route("/api/data")
def data():
    return jsonify(records(group_data))


@app.route("/api/scatter")
def scatter():
    return jsonify(records(scatter_data))


# ==========================================
# 10. RUN APPLICATION
# ==========================================

if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)