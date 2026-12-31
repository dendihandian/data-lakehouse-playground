-- Page views with clean types. Leaves out names and email addresses, which the
-- analyses do not need.
select
    id,
    accessed_at,
    cast(accessed_at as date) as accessed_date,
    session_id,
    user_id,
    ip_address,
    country,
    city,
    latitude,
    longitude,
    page_url,
    referrer,
    cast(status_code as integer) as status_code,
    cast(response_time_ms as integer) as response_time_ms,
    device_type,
    os,
    browser,
    language
from {{ source('bronze', 'user_traffic') }}
-- A load that is retried can append the same rows twice: keep one of each.
qualify row_number() over (partition by id order by _dlt_load_id desc) = 1
