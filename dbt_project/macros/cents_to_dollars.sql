{% macro cents_to_dollars(column_name, precision=2) %}
    round(cast({{ column_name }} as numeric(18, 2)), {{ precision }})
{% endmacro %}
