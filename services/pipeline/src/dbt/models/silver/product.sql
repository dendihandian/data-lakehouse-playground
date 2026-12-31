-- Products with money and ratings as decimals again. JSON has no decimal type,
-- so they arrive as floating-point numbers.
select
    id,
    sku,
    barcode,
    name,
    description,
    category,
    brand,
    color,
    cast(price as decimal(10, 2)) as price,
    cast(cost as decimal(10, 2)) as cost,
    currency,
    cast(stock_quantity as integer) as stock_quantity,
    cast(weight_grams as integer) as weight_grams,
    cast(rating as decimal(2, 1)) as rating,
    cast(review_count as integer) as review_count,
    is_active,
    created_at,
    updated_at
from {{ source('bronze', 'product') }}
