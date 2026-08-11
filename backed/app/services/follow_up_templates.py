from app.services.follow_up_strategy import FollowUpResult


class TemplateFollowUpStrategy:
    PROBE_TEMPLATES = (
        "能具体说一下{keyword}的实现细节吗？",
        "你刚才提到了{keyword}，能展开讲讲吗？",
    )
    CLARIFY_TEMPLATES = (
        "你提到的'{keyword}'具体是指什么？",
        "关于'{keyword}'，能再明确一下吗？",
    )
    CHALLENGE_TEMPLATES = (
        "如果在{keyword}方面遇到极端情况，你会怎么处理？",
        "关于{keyword}，有没有考虑过其他可能性？",
    )
    GENERIC_TEMPLATE = "能再详细说明一下你的思路吗？"

    def generate(self, intent: str, keyword: str | None, question_text: str) -> FollowUpResult:
        normalized_keyword = (keyword or "").strip()
        if not normalized_keyword:
            question = self.GENERIC_TEMPLATE
        else:
            template = self._pick_template(intent)
            question = template.format(keyword=normalized_keyword)

        return FollowUpResult(
            question=question,
            intent=intent,
            reason="template_follow_up",
            confidence="low",
            source="template",
            question_id=None,
            question_category=None,
        )

    def _pick_template(self, intent: str) -> str:
        if intent == "clarify":
            return self.CLARIFY_TEMPLATES[0]
        if intent == "challenge":
            return self.CHALLENGE_TEMPLATES[0]
        return self.PROBE_TEMPLATES[0]
