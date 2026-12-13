Feature: Lakehouse medallion pipeline
  As a data engineer
  I want bronze-to-gold tables with versions and lineage
  So that downstream consumers can trust and audit the data

  Scenario: Silver layer is cleaned and gold totals reconcile
    Given a built demo lakehouse
    When I read the silver cleaned_orders table
    Then it has no null regions and unique order ids
    And the gold total revenue equals the silver amount sum

  Scenario: Time travel exposes schema evolution
    Given a built demo lakehouse with two silver versions
    When I read version 1 and version 2 of cleaned_orders
    Then version 1 lacks the discount_applied column
    And version 2 has the discount_applied column

  Scenario: Lineage connects bronze to silver to gold
    Given a built demo lakehouse
    When I get the lineage graph
    Then bronze.raw_orders feeds silver.cleaned_orders
    And silver.cleaned_orders feeds gold.daily_revenue_by_region
