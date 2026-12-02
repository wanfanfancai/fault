"""规则监测。持续条件按采样条数累计，不把条数当成秒。不调用模型。"""

from dataclasses import dataclass, field, replace
from datetime import datetime, time, timedelta
from uuid import UUID

from app.domain.contracts import AlertRuleDraft, RuleOperator, TelemetryPoint


@dataclass(frozen=True)
class CompiledRule:
    id: UUID
    draft: AlertRuleDraft


@dataclass
class MonitorState:
    count: int = 0
    good_count: int = 0
    # 每条规则自己的连续条数。警告和严重不能共用同一个计数。
    rule_counts: dict = field(default_factory=dict)
    active_event_id: str | None = None
    active_rule_id: str | None = None
    active_duration: int = 0
    active_operator: str | None = None
    active_threshold: float | None = None
    active_recovery_threshold: float | None = None
    silence_until: datetime | None = None


@dataclass
class Decision:
    state: MonitorState
    action: str
    rule: CompiledRule | None = None
    notify: bool = False
    analyze: bool = False


def applicable_rules(rules: list[CompiledRule], device_id: str) -> list[CompiledRule]:
    """同一设备同一通道只要有启用的专用规则，就不再套用产品通用规则。"""
    specific = [rule for rule in rules if rule.draft.device_id == device_id]
    if specific:
        return specific
    return [rule for rule in rules if rule.draft.device_id is None]


def within_effective_period(draft: AlertRuleDraft, at: datetime) -> bool:
    if draft.effective_start is None or draft.effective_end is None:
        return True
    if draft.effective_start == draft.effective_end:
        return True
    clock = at.timetz().replace(tzinfo=None)
    return _clock_in_period(clock, draft.effective_start, draft.effective_end)


def _clock_in_period(clock: time, start: time, end: time) -> bool:
    if start < end:
        return start <= clock < end
    return clock >= start or clock < end


def sample_recovered(draft: AlertRuleDraft, value: float) -> bool:
    state = MonitorState(
        active_operator=draft.operator.value,
        active_threshold=draft.threshold,
        active_recovery_threshold=draft.recovery_threshold,
    )
    return _recovered_value(state, value)


def breaches(draft: AlertRuleDraft, value: float) -> bool:
    if draft.operator == RuleOperator.GE:
        return value >= draft.threshold
    return value < draft.threshold


def severity_key(rule: CompiledRule) -> tuple:
    if rule.draft.operator == RuleOperator.GE:
        return (rule.draft.threshold,)
    return (-rule.draft.threshold,)


def _stricter_than_active(rule: CompiledRule, state: MonitorState) -> bool:
    if state.active_operator is None or state.active_threshold is None:
        return False
    if rule.draft.operator.value != state.active_operator:
        return True
    if rule.draft.operator == RuleOperator.GE:
        return rule.draft.threshold > state.active_threshold
    return rule.draft.threshold < state.active_threshold


def _recovered_value(state: MonitorState, value: float) -> bool:
    if state.active_operator is None or state.active_threshold is None:
        return True
    if state.active_recovery_threshold is not None:
        if state.active_operator == RuleOperator.GE.value:
            return value < state.active_recovery_threshold
        return value > state.active_recovery_threshold
    if state.active_operator == RuleOperator.GE.value:
        return value < state.active_threshold
    return value >= state.active_threshold


def _arm(state: MonitorState, rule: CompiledRule, now: datetime) -> MonitorState:
    return replace(
        state,
        active_rule_id=str(rule.id),
        active_duration=rule.draft.duration_count,
        active_operator=rule.draft.operator.value,
        active_threshold=rule.draft.threshold,
        active_recovery_threshold=rule.draft.recovery_threshold,
        silence_until=now + timedelta(seconds=rule.draft.silence_seconds),
    )


def evaluate(
    point: TelemetryPoint,
    rules: list[CompiledRule],
    state: MonitorState,
    now: datetime,
) -> Decision:
    pool = applicable_rules(rules, point.device_id)
    if not pool:
        return Decision(state=state, action="no_rule")
    in_window = [rule for rule in pool if within_effective_period(rule.draft, point.source_time)]
    if not in_window:
        return Decision(state=state, action="paused")
    matching = [rule for rule in in_window if breaches(rule.draft, point.value)]
    if not matching:
        return _clear_or_recover(point, state)
    counts = dict(state.rule_counts)
    matched_ids = {str(rule.id) for rule in matching}
    for rule in in_window:
        key = str(rule.id)
        counts[key] = int(counts.get(key, 0)) + 1 if key in matched_ids else 0
    ready = [rule for rule in matching if counts[str(rule.id)] >= rule.draft.duration_count]
    if not ready:
        lead = max(matching, key=severity_key)
        pending = replace(state, count=counts[str(lead.id)], good_count=0, rule_counts=counts)
        return Decision(state=pending, action="counting")
    chosen = max(ready, key=severity_key)
    counted = replace(state, count=counts[str(chosen.id)], good_count=0, rule_counts=counts)
    if state.active_event_id is None:
        return Decision(
            state=_arm(counted, chosen, now),
            action="open",
            rule=chosen,
            notify=True,
            analyze=True,
        )
    if str(chosen.id) != state.active_rule_id and _stricter_than_active(chosen, state):
        return Decision(
            state=_arm(counted, chosen, now),
            action="upgrade",
            rule=chosen,
            notify=True,
            analyze=False,
        )
    notify = not (state.silence_until is not None and now < state.silence_until)
    refreshed = _arm(counted, chosen, now) if notify else counted
    if not notify:
        refreshed = replace(counted, silence_until=state.silence_until)
    return Decision(state=refreshed, action="ongoing", rule=chosen, notify=notify, analyze=False)


def _clear_or_recover(point: TelemetryPoint, state: MonitorState) -> Decision:
    if state.active_event_id is None:
        return Decision(state=replace(state, count=0, good_count=0, rule_counts={}), action="cleared")
    if not _recovered_value(state, point.value):
        return Decision(state=replace(state, count=0, rule_counts={}), action="deadband")
    good_count = state.good_count + 1
    needed = max(state.active_duration, 1)
    if good_count >= needed:
        return Decision(state=MonitorState(), action="recovered")
    return Decision(
        state=replace(state, count=0, good_count=good_count, rule_counts={}), action="recovering"
    )
