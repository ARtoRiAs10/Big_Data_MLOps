Feature: OWASP-informed input security
  As a security reviewer
  I want the SQL and identifier surfaces hardened
  So that dashboard inputs cannot escape their intended read-only scope

  Scenario: The lakehouse query surface rejects writes
    Given a built demo lakehouse
    When I submit a DELETE statement to the query API
    Then the query is rejected before execution

  Scenario: Malicious table names are rejected
    Given a feature store backed by a temporary database
    When I write features to a table named with an injected statement
    Then the write is rejected with a validation error
