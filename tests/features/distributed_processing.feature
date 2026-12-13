Feature: Distributed data processing
  As a data engineer
  I want pandas and Dask pipelines over partitioned parquet
  So that distributed results match the single-machine baseline

  Scenario: Pandas pipeline totals every generated transaction
    Given a generated dataset of 20000 rows in 4 partitions
    When I run the pandas pipeline
    Then transaction counts sum to 20000
    And revenue is sorted descending

  Scenario: Dask pipeline matches pandas revenue
    Given a generated dataset of 20000 rows in 4 partitions
    When I run both the pandas and Dask pipelines
    Then regional revenue totals agree for every group
