{#
  Decides the schema (folder) each model is built in.
  dbt's default is <target schema>_<custom schema>, for example dev_marts.
  We keep that for dev and ci, so each person and each pull request has its own copy,
  but in prod we want clean names: staging, marts, reference.
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- elif target.name == 'prod' -%}
        {{ custom_schema_name | trim }}
    {%- else -%}
        {{ target.schema }}_{{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
