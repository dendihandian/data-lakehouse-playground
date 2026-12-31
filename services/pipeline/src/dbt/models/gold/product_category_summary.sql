select
    category,
    count(*) as products,
    count(*) filter (where is_active) as active_products,
    round(avg(price), 2) as avg_price,
    round(avg((price - cost) / price) * 100, 1) as avg_margin_pct,
    sum(stock_quantity) as units_in_stock,
    sum(stock_quantity * cost) as stock_value_at_cost
from {{ ref('product') }}
group by category
