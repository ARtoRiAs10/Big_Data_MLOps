Feature: MLOps CI/CD promotion pipeline
  As an ML platform engineer
  I want candidates gated before promotion
  So that production only serves models that pass quality checks

  Scenario: A candidate below an unreachable gate is never promoted
    Given the CICD simulation with quality gate AUC 0.99
    When I run it for 2 days
    Then no day is promoted
    And every decision is a rejection

  Scenario: Daily batches are labelled classification data
    Given day 3 of the batch generator
    When I generate a batch of 100 samples
    Then it has 6 feature columns plus a binary target
