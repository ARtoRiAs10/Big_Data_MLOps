Feature: Realtime recommendation engine
  As a streaming platform user
  I want recommendations to improve as events arrive
  So that ranking quality rises without retraining from scratch

  Scenario: Streaming updates improve ranking quality
    Given a streaming simulation with 10 users and 20 items
    When I process events in micro-batches
    Then the final rolling rank correlation exceeds the first batch correlation
    And hit rates stay between 0 and 1

  Scenario: Recommendations exclude already seen items
    Given an incremental matrix factorization model
    When I recommend 3 items excluding items 1, 2 and 3 for user 0
    Then exactly 3 items are returned
    And none of the excluded items appear
