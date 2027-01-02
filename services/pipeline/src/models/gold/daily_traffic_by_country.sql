-- Page views, sessions and users per day and country.
select
    accessed_date,
    country,
    count(*) as page_views,
    count(distinct session_id) as sessions,
    count(distinct user_id) as users,
    round(avg(response_time_ms), 1) as avg_response_time_ms,
    count(*) filter (where status_code >= 400) as error_page_views
from silver.user_traffic
group by accessed_date, country
