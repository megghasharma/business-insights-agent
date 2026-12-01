"""Generate sample sales dataset for agent demo."""
import pandas as pd, numpy as np, pathlib

def main():
    np.random.seed(77)
    N = 2000

    dates = pd.date_range("2024-01-01", periods=365, freq="D")
    date = np.random.choice(dates, N)
    product = np.random.choice(
        ["Widget Pro", "Widget Basic", "Service Plan A", "Service Plan B",
         "Accessory Pack", "Premium Bundle", "Starter Kit"],
        N, p=[.20, .18, .15, .12, .12, .13, .10])
    region = np.random.choice(["London", "Midlands", "North", "South", "Scotland", "Wales"], N,
                               p=[.25, .18, .15, .17, .13, .12])
    channel = np.random.choice(["Online", "In-Store", "Partner", "Phone"], N, p=[.40, .25, .20, .15])
    rep = np.random.choice([f"Rep-{i:02d}" for i in range(1, 16)], N)

    base_price = {"Widget Pro": 199, "Widget Basic": 79, "Service Plan A": 149,
                  "Service Plan B": 99, "Accessory Pack": 39, "Premium Bundle": 349, "Starter Kit": 59}
    unit_price = np.array([base_price[p] * np.random.uniform(0.85, 1.15) for p in product]).round(2)
    quantity = np.random.poisson(3, N) + 1
    discount_pct = np.random.choice([0, 0, 0, 5, 10, 15, 20], N).astype(float)
    revenue = np.round(unit_price * quantity * (1 - discount_pct / 100), 2)
    cost = np.round(revenue * np.random.uniform(0.35, 0.65, N), 2)
    profit = revenue - cost
    customer_type = np.random.choice(["New", "Returning", "Enterprise"], N, p=[.35, .45, .20])
    satisfaction = np.random.randint(1, 11, N)

    df = pd.DataFrame(dict(
        date=date, product=product, region=region, channel=channel,
        sales_rep=rep, unit_price=unit_price, quantity=quantity,
        discount_pct=discount_pct, revenue=revenue, cost=cost, profit=profit,
        customer_type=customer_type, satisfaction_score=satisfaction))
    df = df.sort_values("date").reset_index(drop=True)

    out = pathlib.Path(__file__).parent / "sales_data.csv"
    df.to_csv(out, index=False)
    print(f"Created {N} records | Revenue: £{revenue.sum():,.0f} | Profit: £{profit.sum():,.0f}")

if __name__ == "__main__":
    main()
