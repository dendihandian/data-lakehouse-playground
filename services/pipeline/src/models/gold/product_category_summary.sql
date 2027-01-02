-- Product counts, prices, margins and stock per category. DuckDB sums
-- integers into 128-bit numbers, so units_in_stock is cast back to 64 bits.
select
    category,
    count(*) as products,
    count(*) filter (where is_active) as active_products,
    round(avg(price), 2) as avg_price,
    round(avg((price - cost) / price) * 100, 1) as avg_margin_pct,
    cast(sum(stock_quantity) as bigint) as units_in_stock,
    sum(stock_quantity * cost) as stock_value_at_cost
from silver.product
group by category
