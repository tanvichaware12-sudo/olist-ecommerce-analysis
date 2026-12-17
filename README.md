# 🚚 Olist E-Commerce: Delivery Performance & Customer Satisfaction

![Dashboard Page 1](images/dashboard_page1.png.png)
![Dashboard Page 2](images/dashboard_page2.png.png)

**Tools:** Excel · SQL (MySQL) · Python (pandas, matplotlib) · Power BI
**Dataset:** [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce): real, anonymised orders from a Brazilian marketplace (2016–2018). This project uses 4 of its 9 tables: orders, order items, customers and reviews.

## 🎯 Business Problem
Olist connects small sellers with customers across Brazil. Management wants to know:
1. **How is the business doing?** (orders, revenue, delivery time)
2. **Do late deliveries hurt customer reviews?**
3. **Where should Olist fix delivery first?**

## 📌 Key Results (96,470 delivered orders)
| KPI | Value |
|---|---|
| Product revenue | **R$ 13.22M** |
| Average order value | R$ 159.87 |
| Average delivery time | 12.1 days |
| Late deliveries | **7,826 (8.1%)** |
| Average review score | 4.14 / 5 |
| Repeat customers | 3.0% |

## 🔍 Key Insights
1. **Late deliveries destroy reviews.** On-time orders average **4.28 stars**; late orders average **2.55**. **46.7%** of late orders get a 1-star review, compared with **6.8%** of on-time orders.
2. **Every extra day makes it worse.** Average review falls from 4.28 (on time) to 3.16 (1–7 days late) and **1.7** (more than a week late).
3. **Rio de Janeiro (RJ) is the priority.** It brings **13.3% of revenue** (the 2nd-largest state) but **13.5%** of its orders arrive late, versus 5.9% in São Paulo.
4. **The north-east is slowest.** MA (19.7% late), CE (15.3%) and BA (14.0%) have the highest late rates and deliveries of 19–21 days on average.
5. **Delivery breaks down at peak times.** Late rate jumped to **14.3%** in Nov 2017 (Black Friday) and **21.4%** in March 2018, and reviews dropped with it.
6. **Orders grew about 3.8×** from early 2017 (1,650/month) to mid-2018 (6,201/month), but only **3% of customers order again**.
7. **4,276 late orders received 1–2 stars**, linked to **R$ 669,663** of revenue.

## 💡 Recommendations
| # | Action | Why |
|---|---|---|
| 1 | Fix delivery in **RJ** first: carrier review, regional stock | Largest late volume among big markets (13.5% late, 13.3% of revenue) |
| 2 | Set **realistic delivery dates** for MA, CE, BA, PA | Late vs. promise is what hurts reviews, not distance alone |
| 3 | Add carrier capacity before **Black Friday** and other peaks | Late rate tripled in Nov 2017 and Feb–Mar 2018 |
| 4 | Send proactive **delay messages + small vouchers** when an order will be late | Protects reviews for orders already running late |
| 5 | Start a **repeat-purchase program** (email, loyalty discount) | Only 3% of customers buy again |

## 📊 Charts
| | |
|---|---|
| ![](images/01_monthly_orders.png) | ![](images/02_review_by_lateness.png) |
| ![](images/03_star_distribution.png) | ![](images/04_late_by_state.png) |
| ![](images/05_revenue_by_state.png) | |

## 🗄️ SQL Results (MySQL)

**Overall KPIs**

![](images/sql_q3_on_time_vs_late.png.png)

**On time vs late (key insight)**

![](images/sql_q2_kpis.png.png)

**Revenue at risk**

![](images/sql_q12_revenue_at_risk.png.png)

## 🛠️ Process
1. **Data validation & cleaning (Python):**
   - Converted 5 date columns from text to datetime
   - 8 delivered orders had no delivery date → kept for sales, excluded from delivery analysis
   - Review comments containing commas had split into extra columns → kept only the review score (all scores valid 1–5)
   - 559 orders had more than one review → kept the latest review per order
   - Summed product price and freight from 112,650 item rows into one total per order
   - Excluded incomplete months (2016, Sep–Oct 2018) from the monthly trend
2. **JOINs:** combined orders + customers + order items + reviews into one order-level table.
3. **New columns:** delivery days, days vs. promised date, late flag, late bucket, purchase month, order value.
4. **SQL analysis:** 12 MySQL queries using **INNER/LEFT JOINs**, CTEs, subqueries, CASE WHEN, HAVING and window functions (**LAG**, RANK, SUM OVER).
5. **Excel:** delivered-orders table with live KPI and state summaries (COUNTIFS, SUMIFS, AVERAGEIFS), a cleaning log and a data dictionary.
6. **Power BI:** 2-page interactive dashboard. **Overview** (KPIs, review by lateness, monthly trend, late % by state, top-10 state table) and **Action Plan** (revenue at risk, star ratings on time vs late, recommendations), with State and Delivery-status slicers and DAX measures (CALCULATE, DIVIDE, SUMMARIZE, ALLEXCEPT).

## 📁 Project Structure
```
olist-ecommerce-analysis/
├── data/
│   ├── clean/orders_clean.csv          # one row per order (used in Power BI)
│   ├── clean/sql_*.csv                 # 4 clean tables for MySQL
│   ├── clean/cleaning_log.csv
│   └── Olist_Delivery_Reviews.xlsx     # Excel summary, cleaning log, data dictionary
├── python/olist_analysis.py            # cleaning + joins + analysis + charts
├── sql/olist_analysis.sql              # setup + 12 business queries (MySQL)
├── powerbi/Olist_Dashboard.pbix        # 2-page Power BI dashboard
├── images/                             # charts, dashboard and SQL screenshots
└── README.md
```
Raw data: download the 4 CSVs (orders, order_items, customers, order_reviews) from Kaggle into `data/raw/`.

## ▶️ How to Run
```bash
pip install pandas matplotlib
python python/olist_analysis.py
```
Then follow the setup steps at the top of `sql/olist_analysis.sql` to load the 4 clean tables into MySQL.

## ⚠️ Limitations
- Review scores show **association, not causation**: late orders may also differ in other ways (product type, seller).
- Product categories, sellers and payments were left out to keep the scope focused on delivery and reviews.
- The data ends in 2018, so it shows how the business behaved then, not today.
