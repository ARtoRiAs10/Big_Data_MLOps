Feature: A/B testing platform
  As an experimentation platform user
  I want sequential statistics and adaptive allocation
  So that decisions are valid under continuous monitoring and regret is low

  Scenario: Fixed split test reports the true lift
    Given the fixed AB test simulator with true rates 0.10 and 0.12
    When I run the 30-day fixed split experiment
    Then variant B's cumulative rate exceeds variant A's
    And every always-valid p-value is between 0 and 1

  Scenario: Thompson sampling concentrates traffic on the best arm
    Given the Thompson sampling bandit with true rates 0.10, 0.12 and 0.08
    When I run the bandit for 6000 arrivals
    Then arm B received the most pulls
    And total pulls equal the number of arrivals
