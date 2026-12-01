{#
    Where a staging model reads from.

    demo target: the made-up table in seeds/ (demo_subscribers, demo_forms, ...).
    any other target: the raw table the extractor loaded (raw.subscribers, raw.forms, ...).

    Both have the same columns, so every model after this point is the same in both cases.
#}
{% macro kit_raw(table_name) %}
    {%- if target.name == 'demo' -%}
        {{ ref('demo_' ~ table_name) }}
    {%- else -%}
        {{ source('kit', table_name) }}
    {%- endif -%}
{% endmacro %}
