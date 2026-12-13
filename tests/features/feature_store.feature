Feature: Feature store point-in-time correctness
  As an ML engineer
  I want training features joined as-of each label timestamp
  So that no future information leaks into training data

  Scenario: A label never sees future feature values
    Given a feature store with entity 7 events worth 10, 20 and 30 over time
    When I request historical features as of the middle event time
    Then the joined value is the latest value not after that time
    And it is never the future value

  Scenario: Online serving returns the latest snapshot or null
    Given an online store updated for entity 7
    When I request online features for entity 7 and an unknown entity
    Then the known entity returns its stored value
    And the unknown entity returns null
