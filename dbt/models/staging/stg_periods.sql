select
    to_char(d, 'YYYYMM')                                 as period,
    d::date                                              as period_start,
    (d + interval '1 month' - interval '1 day')::date    as period_end
from generate_series('{{ var("start_period") }}'::date, '{{ var("end_period") }}'::date, interval '1 month') as d
