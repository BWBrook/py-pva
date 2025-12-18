from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from .config import (
    ActionConfig,
    ActionTriggerConfig,
    GeneticsSourceConfig,
    HarvestActionConfig,
    PluginActionConfig,
    SupplementationActionConfig,
    TranslocationActionConfig,
)
from .genetics import GeneticsState
from .model.population import Population
from .model.sampling import deterministic_multinomial
from .plugins import PluginError, get_management_action


def _compare(op: str, left: float, right: float) -> bool:
    if op == "<":
        return left < right
    if op == "<=":
        return left <= right
    if op == ">":
        return left > right
    if op == ">=":
        return left >= right
    if op == "==":
        return left == right
    if op == "!=":
        return left != right
    raise ValueError(f"Unsupported op: {op!r}")


def _metric_value_single(pop: Population, metric: str) -> float:
    if metric == "total":
        return float(pop.total_population())
    if metric == "female":
        return float(int(pop.female.sum()))
    if metric == "male":
        return float(int(pop.male.sum()))
    raise ValueError(f"Unsupported metric for single-pop: {metric!r}")


def _metric_value_metapop(
    pops: list[Population],
    enabled: list[bool],
    *,
    metric: str,
    patch_idx: int | None,
) -> float:
    if patch_idx is not None:
        pop = pops[patch_idx]
        if metric == "total":
            return float(pop.total_population())
        if metric == "female":
            return float(int(pop.female.sum()))
        if metric == "male":
            return float(int(pop.male.sum()))
        raise ValueError(f"Unsupported patch metric: {metric!r}")

    if metric == "occupied_patches":
        return float(sum(1 for p in pops if p.total_population() > 0))
    if metric == "enabled_patches":
        return float(sum(1 for e in enabled if e))
    if metric == "total":
        return float(sum(p.total_population() for p in pops))
    if metric == "female":
        return float(sum(int(p.female.sum()) for p in pops))
    if metric == "male":
        return float(sum(int(p.male.sum()) for p in pops))
    raise ValueError(f"Unsupported metapop metric: {metric!r}")


def _trigger_is_met(
    trigger: ActionTriggerConfig,
    *,
    pop: Population | None,
    pops: list[Population] | None,
    enabled: list[bool] | None,
    patch_index: dict[str, int] | None,
) -> tuple[bool, float]:
    if pops is None:
        assert pop is not None
        observed = _metric_value_single(pop, trigger.metric)
        return _compare(trigger.op, observed, float(trigger.value)), observed

    assert enabled is not None
    patch_idx = None
    if trigger.patch is not None:
        if patch_index is None or trigger.patch not in patch_index:
            raise ValueError(f"Unknown patch in trigger: {trigger.patch}")
        patch_idx = int(patch_index[trigger.patch])

    observed = _metric_value_metapop(
        pops,
        enabled,
        metric=trigger.metric,
        patch_idx=patch_idx,
    )
    return _compare(trigger.op, observed, float(trigger.value)), observed


def _zeros(classes: int) -> np.ndarray:
    return np.zeros(int(classes), dtype=int)


def _apply_harvest_to_population(
    pop: Population,
    *,
    classes_sel: list[int] | None,
    sex: str,
    mode: str,
    quota: int | None,
    proportion: float | None,
    rng: np.random.Generator,
    demo_noise: bool,
) -> tuple[np.ndarray, np.ndarray]:
    classes = int(pop.female.shape[0])
    idxs = list(range(classes)) if classes_sel is None else [int(i) for i in classes_sel]

    removed_f = _zeros(classes)
    removed_m = _zeros(classes)

    if mode == "proportional":
        assert proportion is not None
        p = float(proportion)
        for i in idxs:
            if sex in {"female", "both"}:
                n = int(pop.female[i])
                r = int(rng.binomial(n, p)) if demo_noise else round(n * p)
                removed_f[i] = r
            if sex in {"male", "both"}:
                n = int(pop.male[i])
                r = int(rng.binomial(n, p)) if demo_noise else round(n * p)
                removed_m[i] = r
    elif mode == "quota":
        assert quota is not None
        buckets: list[tuple[str, int]] = []
        counts: list[int] = []
        for i in idxs:
            if sex in {"female", "both"}:
                buckets.append(("female", i))
                counts.append(int(pop.female[i]))
            if sex in {"male", "both"}:
                buckets.append(("male", i))
                counts.append(int(pop.male[i]))

        total = int(sum(counts))
        q = int(min(int(quota), total))
        if q > 0 and total > 0:
            pop_vec = np.asarray(counts, dtype=int)
            if demo_noise:
                alloc = rng.multivariate_hypergeometric(pop_vec, q)
            else:
                alloc = deterministic_multinomial(q, pop_vec.astype(float))
            for (s, i), r in zip(buckets, alloc, strict=True):
                if s == "female":
                    removed_f[i] += int(r)
                else:
                    removed_m[i] += int(r)
    else:
        raise ValueError(f"Unsupported harvest mode: {mode!r}")

    pop.female = pop.female - removed_f
    pop.male = pop.male - removed_m
    if (pop.female < 0).any() or (pop.male < 0).any():  # pragma: no cover
        raise ValueError("Harvest produced negative counts (bug)")
    return removed_f, removed_m


def _to_json_array(arr: np.ndarray | None) -> str:
    if arr is None:
        return "[]"
    return json.dumps([int(x) for x in arr.tolist()], separators=(",", ":"), ensure_ascii=False)


def _coerce_class_array(value: object) -> str:
    if value is None:
        return "[]"
    if isinstance(value, str):
        return value
    if isinstance(value, np.ndarray):
        return _to_json_array(value.astype(int, copy=False))
    if isinstance(value, list):
        try:
            ints = [int(x) for x in value]
        except (TypeError, ValueError):
            return json.dumps(value, separators=(",", ":"), ensure_ascii=False)
        return json.dumps(ints, separators=(",", ":"), ensure_ascii=False)
    return str(value)


def _normalize_plugin_action_events(
    raw: object,
    *,
    replicate: int,
    time_step: int,
    action: PluginActionConfig,
) -> list[dict[str, Any]]:
    if raw is None:
        return []
    events: list[dict[str, Any]] = []
    if isinstance(raw, dict):
        raw = [raw]
    if not isinstance(raw, list):
        raise ValueError(
            f"Action plugin {action.kind!r} must return a list of event dicts "
            f"(got {type(raw).__name__})"
        )
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError(
                f"Action plugin {action.kind!r} returned a non-dict event "
                f"(got {type(item).__name__})"
            )
        ev = dict(item)
        ev.setdefault("replicate", int(replicate))
        ev.setdefault("time_step", int(time_step))
        ev.setdefault("action_id", str(action.id))
        ev.setdefault("kind", str(action.kind))
        ev.setdefault("patch", "")
        ev.setdefault("from_patch", "")
        ev.setdefault("to_patch", "")
        ev["female_by_class"] = _coerce_class_array(ev.get("female_by_class", "[]"))
        ev["male_by_class"] = _coerce_class_array(ev.get("male_by_class", "[]"))
        ev.setdefault("note", "")
        events.append(ev)
    return events


@dataclass(slots=True)
class ActionRunner:
    actions: list[ActionConfig]
    patch_index: dict[str, int] | None = None
    applied_counts: dict[str, int] = field(default_factory=dict)

    def apply_single(
        self,
        pop: Population,
        *,
        replicate: int,
        time_step: int,
        rng: np.random.Generator,
        demo_noise: bool,
        genetics: GeneticsState | None = None,
        external_source: GeneticsSourceConfig | None = None,
    ) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        for a in self.actions:
            count = int(self.applied_counts.get(a.id, 0))
            if count >= int(a.max_applications):
                continue

            should_apply = False
            note = ""
            if a.at_time_step is not None:
                should_apply = int(time_step) == int(a.at_time_step)
                note = "schedule"
            else:
                assert a.trigger is not None
                met, observed = _trigger_is_met(
                    a.trigger,
                    pop=pop,
                    pops=None,
                    enabled=None,
                    patch_index=None,
                )
                should_apply = met
                note = (
                    f"trigger metric={a.trigger.metric} op={a.trigger.op} "
                    f"value={a.trigger.value} observed={observed}"
                )

            if not should_apply:
                continue

            if isinstance(a, HarvestActionConfig):
                removed_f, removed_m = _apply_harvest_to_population(
                    pop,
                    classes_sel=a.classes,
                    sex=a.sex,
                    mode=a.mode,
                    quota=a.quota,
                    proportion=a.proportion,
                    rng=rng,
                    demo_noise=demo_noise,
                )
                events.append(
                    {
                        "replicate": int(replicate),
                        "time_step": int(time_step),
                        "action_id": a.id,
                        "kind": a.kind,
                        "patch": "",
                        "from_patch": "",
                        "to_patch": "",
                        "female_by_class": _to_json_array(removed_f),
                        "male_by_class": _to_json_array(removed_m),
                        "note": note,
                    }
                )
            elif isinstance(a, SupplementationActionConfig):
                classes = int(pop.female.shape[0])
                add_f = (
                    _zeros(classes)
                    if a.female_by_class is None
                    else np.asarray(a.female_by_class, dtype=int)
                )
                add_m = (
                    _zeros(classes)
                    if a.male_by_class is None
                    else np.asarray(a.male_by_class, dtype=int)
                )
                if genetics is not None:
                    src = (
                        a.source_genetics
                        if a.source_genetics is not None
                        else (external_source or GeneticsSourceConfig())
                    )
                    genetics.mix_incoming(
                        current_census=pop.total_population(),
                        incoming_census=int(add_f.sum() + add_m.sum()),
                        source=src,
                    )
                pop.female = pop.female + add_f
                pop.male = pop.male + add_m
                events.append(
                    {
                        "replicate": int(replicate),
                        "time_step": int(time_step),
                        "action_id": a.id,
                        "kind": a.kind,
                        "patch": "",
                        "from_patch": "",
                        "to_patch": "",
                        "female_by_class": _to_json_array(add_f),
                        "male_by_class": _to_json_array(add_m),
                        "note": note,
                    }
                )
            else:
                if not isinstance(a, PluginActionConfig):
                    raise ValueError(f"Action kind not supported for single-pop: {a.kind!r}")

                try:
                    fn = get_management_action(a.kind)
                except PluginError as exc:
                    raise ValueError(str(exc)) from None
                if fn is None:
                    raise ValueError(
                        f"Unknown management action kind: {a.kind!r} "
                        "(not built-in and no plugin found)."
                    )

                target_patches = None
                plugin_events = fn(
                    action_id=str(a.id),
                    action_kind=str(a.kind),
                    params=dict(a.params),
                    replicate=int(replicate),
                    time_step=int(time_step),
                    rng=rng,
                    demo_noise=bool(demo_noise),
                    pop=pop,
                    pops=None,
                    enabled=None,
                    patch_index=None,
                    target_patches=target_patches,
                    genetics=genetics,
                    external_source=external_source,
                )
                events.extend(
                    _normalize_plugin_action_events(
                        plugin_events, replicate=replicate, time_step=time_step, action=a
                    )
                )

            self.applied_counts[a.id] = count + 1

        return events

    def apply_metapop(
        self,
        pops: list[Population],
        *,
        enabled: list[bool],
        replicate: int,
        time_step: int,
        rng: np.random.Generator,
        demo_noise: bool,
        genetics: list[GeneticsState] | None = None,
        external_source: GeneticsSourceConfig | None = None,
    ) -> list[dict[str, Any]]:
        if self.patch_index is None:
            raise ValueError("patch_index is required for metapop action application")
        events: list[dict[str, Any]] = []

        for a in self.actions:
            count = int(self.applied_counts.get(a.id, 0))
            if count >= int(a.max_applications):
                continue

            should_apply = False
            note = ""
            if a.at_time_step is not None:
                should_apply = int(time_step) == int(a.at_time_step)
                note = "schedule"
            else:
                assert a.trigger is not None
                met, observed = _trigger_is_met(
                    a.trigger,
                    pop=None,
                    pops=pops,
                    enabled=enabled,
                    patch_index=self.patch_index,
                )
                should_apply = met
                note = (
                    f"trigger metric={a.trigger.metric} op={a.trigger.op} "
                    f"value={a.trigger.value} observed={observed}"
                )

            if not should_apply:
                continue

            if isinstance(a, HarvestActionConfig):
                patch_names = list(self.patch_index)
                targets = patch_names if a.patches is None else list(a.patches)
                for name in targets:
                    idx = int(self.patch_index[name])
                    removed_f, removed_m = _apply_harvest_to_population(
                        pops[idx],
                        classes_sel=a.classes,
                        sex=a.sex,
                        mode=a.mode,
                        quota=a.quota,
                        proportion=a.proportion,
                        rng=rng,
                        demo_noise=demo_noise,
                    )
                    events.append(
                        {
                            "replicate": int(replicate),
                            "time_step": int(time_step),
                            "action_id": a.id,
                            "kind": a.kind,
                            "patch": name,
                            "from_patch": "",
                            "to_patch": "",
                            "female_by_class": _to_json_array(removed_f),
                            "male_by_class": _to_json_array(removed_m),
                            "note": note,
                        }
                    )
            elif isinstance(a, SupplementationActionConfig):
                patch_names = list(self.patch_index)
                targets = patch_names if a.patches is None else list(a.patches)
                for name in targets:
                    idx = int(self.patch_index[name])
                    if not enabled[idx]:
                        raise ValueError(
                            "supplementation target patch is disabled at "
                            f"time_step={time_step}: {name}"
                        )
                    classes = int(pops[idx].female.shape[0])
                    add_f = (
                        _zeros(classes)
                        if a.female_by_class is None
                        else np.asarray(a.female_by_class, dtype=int)
                    )
                    add_m = (
                        _zeros(classes)
                        if a.male_by_class is None
                        else np.asarray(a.male_by_class, dtype=int)
                    )
                    if genetics is not None:
                        src = (
                            a.source_genetics
                            if a.source_genetics is not None
                            else (external_source or GeneticsSourceConfig())
                        )
                        genetics[idx].mix_incoming(
                            current_census=pops[idx].total_population(),
                            incoming_census=int(add_f.sum() + add_m.sum()),
                            source=src,
                        )
                    pops[idx].female = pops[idx].female + add_f
                    pops[idx].male = pops[idx].male + add_m
                    events.append(
                        {
                            "replicate": int(replicate),
                            "time_step": int(time_step),
                            "action_id": a.id,
                            "kind": a.kind,
                            "patch": name,
                            "from_patch": "",
                            "to_patch": "",
                            "female_by_class": _to_json_array(add_f),
                            "male_by_class": _to_json_array(add_m),
                            "note": note,
                        }
                    )
            elif isinstance(a, TranslocationActionConfig):
                for m in a.moves:
                    to_idx = int(self.patch_index[m.to_patch])
                    if not enabled[to_idx]:
                        raise ValueError(
                            "translocation target patch is disabled at "
                            f"time_step={time_step}: {m.to_patch}"
                        )
                    classes = int(pops[to_idx].female.shape[0])
                    req_f = (
                        _zeros(classes)
                        if m.female_by_class is None
                        else np.asarray(m.female_by_class, dtype=int)
                    )
                    req_m = (
                        _zeros(classes)
                        if m.male_by_class is None
                        else np.asarray(m.male_by_class, dtype=int)
                    )
                    moved_f = req_f.copy()
                    moved_m = req_m.copy()
                    if m.from_patch is not None:
                        from_idx = int(self.patch_index[m.from_patch])
                        avail_f = pops[from_idx].female
                        avail_m = pops[from_idx].male
                        if bool(m.strict) and ((req_f > avail_f).any() or (req_m > avail_m).any()):
                            raise ValueError(
                                "translocation strict move exceeds donor availability: "
                                f"{m.from_patch} -> {m.to_patch}"
                            )
                        moved_f = np.minimum(req_f, avail_f)
                        moved_m = np.minimum(req_m, avail_m)
                        pops[from_idx].female = pops[from_idx].female - moved_f
                        pops[from_idx].male = pops[from_idx].male - moved_m

                    if genetics is not None:
                        if m.from_patch is not None:
                            assert self.patch_index is not None
                            from_idx2 = int(self.patch_index[m.from_patch])
                            src = GeneticsSourceConfig(
                                inbreeding_coefficient=float(
                                    genetics[from_idx2].inbreeding_coefficient
                                ),
                                gene_diversity=float(genetics[from_idx2].gene_diversity),
                            )
                        else:
                            src = (
                                m.source_genetics
                                if m.source_genetics is not None
                                else (external_source or GeneticsSourceConfig())
                            )
                        genetics[to_idx].mix_incoming(
                            current_census=pops[to_idx].total_population(),
                            incoming_census=int(moved_f.sum() + moved_m.sum()),
                            source=src,
                        )

                    pops[to_idx].female = pops[to_idx].female + moved_f
                    pops[to_idx].male = pops[to_idx].male + moved_m
                    events.append(
                        {
                            "replicate": int(replicate),
                            "time_step": int(time_step),
                            "action_id": a.id,
                            "kind": a.kind,
                            "patch": "",
                            "from_patch": "" if m.from_patch is None else m.from_patch,
                            "to_patch": m.to_patch,
                            "female_by_class": _to_json_array(moved_f),
                            "male_by_class": _to_json_array(moved_m),
                            "note": note,
                        }
                    )
            else:  # pragma: no cover
                if not isinstance(a, PluginActionConfig):
                    raise ValueError(f"Unsupported action type: {type(a).__name__}")

                try:
                    fn = get_management_action(a.kind)
                except PluginError as exc:
                    raise ValueError(str(exc)) from None
                if fn is None:
                    raise ValueError(
                        f"Unknown management action kind: {a.kind!r} "
                        "(not built-in and no plugin found)."
                    )

                patch_names = list(self.patch_index)
                target_patches = patch_names if a.patches is None else list(a.patches)
                plugin_events = fn(
                    action_id=str(a.id),
                    action_kind=str(a.kind),
                    params=dict(a.params),
                    replicate=int(replicate),
                    time_step=int(time_step),
                    rng=rng,
                    demo_noise=bool(demo_noise),
                    pop=None,
                    pops=pops,
                    enabled=enabled,
                    patch_index=self.patch_index,
                    target_patches=target_patches,
                    genetics=genetics,
                    external_source=external_source,
                )
                events.extend(
                    _normalize_plugin_action_events(
                        plugin_events, replicate=replicate, time_step=time_step, action=a
                    )
                )

            self.applied_counts[a.id] = count + 1

        return events
