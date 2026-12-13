Feature: Drift monitoring
  As an ML operator
  I want distribution drift measured against the reference baseline
  So that degraded features raise alerts before predictions suffer

  Scenario: Shifted features are flagged and the control feature is clear
    Given reference and production data with drift severity 1.0
    When I run the drift monitor against a model trained on the reference
    Then credit_score is flagged as drifted with PSI above 0.2
    And debt_ratio shows LOW severity and no drift alert

  Scenario: No drift, no alerts
    Given reference and production data with drift severity 0.0
    When I run the drift monitor against a model trained on the reference
    Then no feature is flagged as drifted
