from dataclasses import dataclass
from typing import Optional


@dataclass
class FollowUpDecisionResult:
    should_follow_up: bool
    intent: Optional[str]
    reason: str


class FollowUpDecision:
    def __init__(self, max_depth: int):
        self.max_depth = max_depth

    def decide(
        self,
        score: float,
        answer_length: int,
        depth: int,
        interview_progress: float,
    ) -> FollowUpDecisionResult:
        if answer_length < 10:
            return FollowUpDecisionResult(False, None, "answer_too_short")

        if score < 30:
            return FollowUpDecisionResult(False, None, "score_too_low")

        if depth >= self.max_depth:
            return FollowUpDecisionResult(False, None, "depth_limit_reached")

        if 10 <= answer_length <= 50 and 50 <= score < 75:
            return FollowUpDecisionResult(True, "probe", "short_answer_probe")

        if score >= 75 and answer_length < 200:
            return FollowUpDecisionResult(True, "challenge", "high_score_challenge")

        return FollowUpDecisionResult(False, None, "not_warranted")
