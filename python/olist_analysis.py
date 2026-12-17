"""
Olist E-Commerce: Delivery Performance & Customer Satisfaction
---------------------------------------------------------------
Business question: Do late deliveries hurt customer reviews, and where
should Olist fix delivery first?

Data: Brazilian E-Commerce Public Dataset by Olist (real, anonymised orders 2016-2018)
Tables used (4 of 9): orders, order_items, customers, order_reviews

Steps:
  1. Load the 4 raw tables
  2. Clean each table (dates, duplicates, broken review columns)
  3. JOIN them into one order-level table
  4. Create new columns (delivery days, late flag, month, order value)
  5. Analyse sales, delivery and reviews
  6. Save charts + clean CSVs (used in SQL and Power BI)

Run from anywhere:  python python/olist_analysis.py
"""

import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
CLEAN = os.path.join(ROOT, "data", "clean")
IMG = os.path.join(ROOT, "images")
os.makedirs(CLEAN, exist_ok=True)
os.makedirs(IMG, exist_ok=True)

# ---------------------------------------------------------------
# 1. Load
# ---------------------------------------------------------------
orders = pd.read_csv(os.path.join(RAW, "olist_orders_dataset.csv"))
items = pd.read_csv(os.path.join(RAW, "olist_order_items_dataset.csv"))
customers = pd.read_csv(os.path.join(RAW, "olist_customers_dataset.csv"))
reviews = pd.read_csv(os.path.join(RAW, "olist_order_reviews_dataset.csv"), low_memory=False)

print("Raw rows -> orders:", len(orders), "| items:", len(items),
      "| customers:", len(customers), "| reviews:", len(reviews))

# ---------------------------------------------------------------
# 2. Clean
# ---------------------------------------------------------------
log = []

# Orders: convert text to dates
date_cols = ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
             "order_delivered_customer_date", "order_estimated_delivery_date"]
for col in date_cols:
    orders[col] = pd.to_datetime(orders[col], errors="coerce")
log.append(("orders", "5 date columns stored as text", "Converted to datetime", len(orders)))

no_date = ((orders.order_status == "delivered") & orders.order_delivered_customer_date.isna()).sum()
log.append(("orders", "Delivered orders with no delivery date", "Kept for sales, excluded from delivery analysis", no_date))

bad_dates = (orders.order_delivered_customer_date < orders.order_purchase_timestamp).sum()
log.append(("orders", "Delivered before purchase (impossible)", "Checked - none found" if bad_dates == 0 else "Excluded", bad_dates))

# Reviews: some comments contain commas, which pushed text into extra columns
extra = [c for c in reviews.columns if c.startswith("Unnamed")]
broken = reviews[extra].notna().any(axis=1).sum() if extra else 0
reviews = reviews[["review_id", "order_id", "review_score", "review_creation_date", "review_answer_timestamp"]].copy()
reviews["review_score"] = pd.to_numeric(reviews["review_score"], errors="coerce")
reviews = reviews[reviews.review_score.between(1, 5)]
log.append(("reviews", "Comment text with commas split into extra columns", "Dropped text columns, kept score (all scores valid 1-5)", broken))

# Some orders have 2-3 reviews -> keep the latest one
reviews["review_answer_timestamp"] = pd.to_datetime(reviews["review_answer_timestamp"], errors="coerce")
multi = reviews.order_id.duplicated().sum()
reviews = (reviews.sort_values("review_answer_timestamp")
                  .drop_duplicates("order_id", keep="last"))
log.append(("reviews", "Orders with more than one review", "Kept the latest review per order", multi))

# Items: one row per product in an order -> total per order
order_value = (items.groupby("order_id")
                    .agg(items_count=("order_item_id", "count"),
                         product_revenue=("price", "sum"),
                         freight=("freight_value", "sum"))
                    .reset_index())
order_value["order_value"] = order_value.product_revenue + order_value.freight
log.append(("order_items", "Multiple product rows per order", "Summed price and freight per order", len(items)))

# ---------------------------------------------------------------
# 3. JOIN into one order-level table
# ---------------------------------------------------------------
df = (orders
      .merge(customers[["customer_id", "customer_unique_id", "customer_city", "customer_state"]],
             on="customer_id", how="left")
      .merge(order_value, on="order_id", how="left")
      .merge(reviews[["order_id", "review_score"]], on="order_id", how="left"))
print("Joined order table:", df.shape)

# ---------------------------------------------------------------
# 4. New columns
# ---------------------------------------------------------------
df["purchase_month"] = df.order_purchase_timestamp.dt.to_period("M").astype(str)
df["delivery_days"] = (df.order_delivered_customer_date - df.order_purchase_timestamp).dt.days
# Round UP to whole days, so an order that is even a few hours late counts as 1 day late
diff = df.order_delivered_customer_date - df.order_estimated_delivery_date
df["days_vs_estimate"] = (diff.dt.total_seconds() / 86400).apply(lambda x: x if pd.isna(x) else int(-(-x // 1)))
df["is_late"] = (df.order_delivered_customer_date > df.order_estimated_delivery_date).astype(int)
df.loc[df.order_delivered_customer_date.isna(), "is_late"] = pd.NA

def late_bucket(d):
    if pd.isna(d):
        return None
    if d <= 0:
        return "On time / early"
    if d <= 7:
        return "1-7 days late"
    if d <= 14:
        return "8-14 days late"
    return "15+ days late"
df["late_bucket"] = df.days_vs_estimate.apply(late_bucket)

# Delivered orders with a delivery date = the base for delivery analysis
dl = df[(df.order_status == "delivered") & df.order_delivered_customer_date.notna()].copy()
dl["is_late"] = dl["is_late"].astype(int)

# Months with very few orders (start/end of the data) -> excluded from the trend
FULL_MONTHS = (dl.purchase_month >= "2017-01") & (dl.purchase_month <= "2018-08")
log.append(("orders", "Incomplete months (2016, Sep-Oct 2018) have very few orders",
            "Excluded from monthly trend only", int((~FULL_MONTHS).sum())))

# Save clean files
keep = ["order_id", "customer_unique_id", "customer_city", "customer_state", "order_status",
        "order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date",
        "purchase_month", "items_count", "product_revenue", "freight", "order_value",
        "delivery_days", "days_vs_estimate", "is_late", "late_bucket", "review_score"]
df[keep].to_csv(os.path.join(CLEAN, "orders_clean.csv"), index=False)
# SQL-ready copies of the 4 tables (clean dates, one review per order, no broken text columns)
orders[["order_id", "customer_id", "order_status", "order_purchase_timestamp",
        "order_delivered_customer_date", "order_estimated_delivery_date"]].to_csv(
    os.path.join(CLEAN, "sql_orders.csv"), index=False, date_format="%Y-%m-%d %H:%M:%S")
items[["order_id", "order_item_id", "product_id", "seller_id", "price", "freight_value"]].to_csv(
    os.path.join(CLEAN, "sql_order_items.csv"), index=False)
customers[["customer_id", "customer_unique_id", "customer_city", "customer_state"]].to_csv(
    os.path.join(CLEAN, "sql_customers.csv"), index=False)
reviews[["order_id", "review_score"]].to_csv(os.path.join(CLEAN, "sql_reviews.csv"), index=False)

pd.DataFrame(log, columns=["table", "issue", "action", "rows_affected"]).to_csv(
    os.path.join(CLEAN, "cleaning_log.csv"), index=False)
print("Clean files saved to", CLEAN)

# ---------------------------------------------------------------
# 5. Analysis
# ---------------------------------------------------------------
print("\n=== KPIs (delivered orders) ===")
n = len(dl)
print(f"Delivered orders        : {n:,}")
print(f"Unique customers        : {dl.customer_unique_id.nunique():,}")
print(f"Product revenue         : R$ {dl.product_revenue.sum():,.0f}")
print(f"Average order value     : R$ {dl.order_value.mean():,.2f}")
print(f"Avg delivery time       : {dl.delivery_days.mean():.1f} days")
print(f"Late deliveries         : {dl.is_late.sum():,} ({100*dl.is_late.mean():.1f}%)")
print(f"Avg review score        : {dl.review_score.mean():.2f} / 5")

rep = dl.groupby("customer_unique_id").order_id.nunique()
print(f"Repeat customers        : {(rep > 1).sum():,} ({100*(rep > 1).mean():.1f}% of customers)")

print("\n--- Review score: on time vs late ---")
rv = dl.groupby("is_late").agg(orders=("order_id", "count"),
                               avg_review=("review_score", "mean"),
                               pct_1_star=("review_score", lambda s: 100 * (s == 1).mean()),
                               pct_5_star=("review_score", lambda s: 100 * (s == 5).mean())).round(2)
rv.index = ["On time", "Late"]
print(rv.to_string())

print("\n--- Review score by how late ---")
order = ["On time / early", "1-7 days late", "8-14 days late", "15+ days late"]
lb = (dl.groupby("late_bucket").agg(orders=("order_id", "count"),
                                     avg_review=("review_score", "mean"))
        .reindex(order).round(2))
print(lb.to_string())

print("\n--- By state (top 10 by revenue) ---")
st = (dl.groupby("customer_state")
        .agg(orders=("order_id", "count"),
             revenue=("product_revenue", "sum"),
             avg_delivery_days=("delivery_days", "mean"),
             late_pct=("is_late", lambda s: 100 * s.mean()),
             avg_review=("review_score", "mean"))
        .round(2).sort_values("revenue", ascending=False))
st["revenue_share_pct"] = (100 * st.revenue / st.revenue.sum()).round(1)
print(st.head(10).to_string())
print("\n--- States with highest late % (min 500 orders) ---")
print(st[st.orders >= 500].sort_values("late_pct", ascending=False).head(6).to_string())

print("\n--- Monthly trend (full months) ---")
mt = (dl[FULL_MONTHS].groupby("purchase_month")
        .agg(orders=("order_id", "count"), revenue=("product_revenue", "sum"),
             late_pct=("is_late", lambda s: 100 * s.mean()),
             avg_review=("review_score", "mean")).round(2))
print(mt.to_string())
first, last = mt.iloc[:3].orders.mean(), mt.iloc[-3:].orders.mean()
print(f"Avg monthly orders: first 3 months {first:,.0f} -> last 3 months {last:,.0f}")

# ---------------------------------------------------------------
# 6. Charts
# ---------------------------------------------------------------
BLUE, RED, GREY = "#2b6cb0", "#c53030", "#a0aec0"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})

# 1 Monthly orders
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.plot(mt.index, mt.orders, color=BLUE, marker="o", lw=2)
ax.set_title("Orders grew strongly through 2017 and levelled off in 2018", loc="left", fontweight="bold")
ax.set_ylabel("Delivered orders")
ax.set_xticks(range(0, len(mt), 2))
ax.set_xticklabels(mt.index[::2], rotation=45, ha="right")
plt.tight_layout(); plt.savefig(os.path.join(IMG, "01_monthly_orders.png"), dpi=120); plt.close()

# 2 Review by lateness
fig, ax = plt.subplots(figsize=(8, 4.5))
cols = [BLUE, RED, RED, RED]
bars = ax.bar(lb.index, lb.avg_review, color=cols)
for b, v in zip(bars, lb.avg_review):
    ax.text(b.get_x() + b.get_width() / 2, v + 0.05, f"{v:.2f}", ha="center")
ax.set_ylim(0, 5)
ax.set_ylabel("Average review score (1-5)")
ax.set_title("The later the delivery, the worse the review", loc="left", fontweight="bold")
plt.tight_layout(); plt.savefig(os.path.join(IMG, "02_review_by_lateness.png"), dpi=120); plt.close()

# 3 Star distribution on time vs late
dist = (dl.groupby("is_late").review_score.value_counts(normalize=True).unstack().fillna(0) * 100)
fig, ax = plt.subplots(figsize=(8, 4.5))
x = range(1, 6)
w = 0.38
ax.bar([i - w / 2 for i in x], dist.loc[0].reindex(x, fill_value=0), w, color=BLUE, label="On time")
ax.bar([i + w / 2 for i in x], dist.loc[1].reindex(x, fill_value=0), w, color=RED, label="Late")
ax.set_xticks(list(x)); ax.set_xlabel("Review score (stars)"); ax.set_ylabel("% of orders")
ax.set_title("Late orders get far more 1-star reviews", loc="left", fontweight="bold")
ax.legend(frameon=False)
plt.tight_layout(); plt.savefig(os.path.join(IMG, "03_star_distribution.png"), dpi=120); plt.close()

# 4 Late % by state
big = st[st.orders >= 500].sort_values("late_pct")
avg = 100 * dl.is_late.mean()
fig, ax = plt.subplots(figsize=(8, 6))
ax.barh(big.index, big.late_pct, color=[RED if v > avg else BLUE for v in big.late_pct])
ax.axvline(avg, color=GREY, ls="--", lw=1)
ax.text(avg + 0.3, 0, f"Avg {avg:.1f}%", color="#4a5568")
ax.set_xlabel("Late deliveries (%)")
ax.set_title("Late deliveries by state (states with 500+ orders)", loc="left", fontweight="bold")
plt.tight_layout(); plt.savefig(os.path.join(IMG, "04_late_by_state.png"), dpi=120); plt.close()

# 5 Revenue by state top 10
t10 = st.head(10).sort_values("revenue")
fig, ax = plt.subplots(figsize=(8, 5))
ax.barh(t10.index, t10.revenue / 1e6, color=BLUE)
for i, (v, s) in enumerate(zip(t10.revenue / 1e6, t10.revenue_share_pct)):
    ax.text(v + 0.05, i, f"R$ {v:.2f}M ({s}%)", va="center", fontsize=9)
ax.set_xlabel("Product revenue (R$ millions)")
ax.set_title("Top 10 states by revenue", loc="left", fontweight="bold")
plt.tight_layout(); plt.savefig(os.path.join(IMG, "05_revenue_by_state.png"), dpi=120); plt.close()

print("\nCharts saved to", IMG)
