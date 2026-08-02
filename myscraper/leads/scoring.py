"""Score Reddit posts for resin printing / CAD commission intent."""

from __future__ import annotations

from dataclasses import dataclass

from myscraper.leads.config import LeadScoutConfig


@dataclass
class ScoredText:
    score: float
    matched_include: list[str]
    matched_intent: list[str]
    matched_exclude: list[str]
    reasons: list[str]


def score_lead(title: str, body: str, config: LeadScoutConfig) -> ScoredText:
    text = f"{title}\n{body}".lower()
    reasons: list[str] = []

    matched_exclude = [kw for kw in config.exclude_keywords if kw in text]
    if matched_exclude:
        return ScoredText(
            score=-10.0,
            matched_include=[],
            matched_intent=[],
            matched_exclude=matched_exclude,
            reasons=[f"excluded: {', '.join(matched_exclude)}"],
        )

    matched_include = [kw for kw in config.include_keywords if kw in text]
    matched_intent = [phrase for phrase in config.intent_phrases if phrase in text]

    score = 0.0
    if matched_include:
        score += min(3.0, 1.0 + 0.5 * (len(matched_include) - 1))
        reasons.append(f"niche terms: {', '.join(matched_include[:5])}")
    if matched_intent:
        score += min(4.0, 1.5 + 0.75 * (len(matched_intent) - 1))
        reasons.append(f"buy/hire intent: {', '.join(matched_intent[:5])}")

    # Soft signals that often appear in paid requests.
    soft_hits = [
        word
        for word in ("budget", "paid", "pay", "quote", "invoice", "deadline", "stl")
        if word in text
    ]
    if soft_hits:
        score += 0.5
        reasons.append(f"soft signals: {', '.join(soft_hits)}")

    if "?" in title:
        score += 0.25
        reasons.append("question-style title")

    return ScoredText(
        score=score,
        matched_include=matched_include,
        matched_intent=matched_intent,
        matched_exclude=[],
        reasons=reasons,
    )
