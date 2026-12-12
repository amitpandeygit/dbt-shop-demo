{#
  A custom generic test, written once and used on any column in YAML:
      data_tests:
        - not_negative
  Like every test, it is a query that returns the bad rows. No rows means the test passes.
#}
{% test not_negative(model, column_name) %}
    select *
    from {{ model }}
    where {{ column_name }} < 0
{% endtest %}
