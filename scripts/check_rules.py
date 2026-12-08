"""Deterministic 4-part voice-leading and scope-aware harmony rule checker.

Usage:
    python scripts/check_rules.py <score.musicxml> \
        --profile profiles/03-dominant7.yaml \
        --style classical \
        --json-out report.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from music21 import interval, key

from harmony_core import (
    VOCAL_RANGES,
    VOICES,
    VerticalSlice,
    analyze_slices_harmony,
    detect_key,
    extract_satb_slices,
    load_profile,
    load_score,
)

VOICE_PAIRS = [
    ("S", "A"),
    ("S", "T"),
    ("S", "B"),
    ("A", "T"),
    ("A", "B"),
    ("T", "B"),
]


@dataclass
class Issue:
    severity: str  # "error" | "warning"
    code: str
    measure: int
    beat: float
    offset: float
    voices: List[str]
    message: str
    short_label: str  # Compact tag for MusicXML annotation


def _simple_interval_semitones(p_low, p_high) -> int:
    return abs(p_high.midi - p_low.midi) % 12


def _interval_name(p1, p2) -> str:
    return interval.Interval(p1, p2).simpleName


def _motion_type(p1_prev, p1_curr, p2_prev, p2_curr) -> str:
    d1 = p1_curr.midi - p1_prev.midi
    d2 = p2_curr.midi - p2_prev.midi
    if d1 == 0 and d2 == 0:
        return "static"
    if d1 == 0 or d2 == 0:
        return "oblique"
    if (d1 > 0 and d2 > 0) or (d1 < 0 and d2 < 0):
        return "similar"
    return "contrary"


def check_score(
    score_path: str,
    profile_path: Optional[str] = None,
    style_override: Optional[str] = None,
    key_override: Optional[str] = None,
) -> Dict[str, Any]:
    profile = load_profile(profile_path)
    style = style_override or profile.get("default_style", "textbook-strict")
    rules_cfg = profile.get("rules", {})

    score = load_score(score_path)
    key_obj = detect_key(score, key_override=key_override)
    parse_warnings: List[str] = []
    slices = extract_satb_slices(score, parse_warnings=parse_warnings)
    analyze_slices_harmony(slices, key_obj, profile)

    issues: List[Issue] = []

    leading_tone_pc = (key_obj.tonic.pitchClass - 1) % 12
    tonic_pc = key_obj.tonic.pitchClass
    dominant_pc = (key_obj.tonic.pitchClass + 7) % 12
    allow_64_types = set(profile.get("allow_64_types", ["cadential", "passing", "pedal"]))

    # 1. Per-slice vertical checks
    for idx, sl in enumerate(slices):
        p = sl.pitches

        # Vocal range check
        for v in VOICES:
            if p[v] is None:
                continue
            lo, hi = VOCAL_RANGES[v]
            if p[v].midi < lo or p[v].midi > hi:
                issues.append(
                    Issue(
                        severity="warning",
                        code="VOCAL_RANGE",
                        measure=sl.measure,
                        beat=sl.beat,
                        offset=sl.offset,
                        voices=[v],
                        message=f"{v} 성부 음역 이탈 ({p[v].nameWithOctave})",
                        short_label=f"음역({v})",
                    )
                )

        # Voice crossing
        inner_crossing_rule = rules_cfg.get("voice_crossing_inner", "error")
        for hi_v, lo_v in (("S", "A"), ("A", "T"), ("T", "B")):
            if p[hi_v] is not None and p[lo_v] is not None and p[hi_v].midi < p[lo_v].midi:
                is_inner_or_tb = (hi_v, lo_v) in (("A", "T"), ("T", "B"))
                sev = (
                    "warning"
                    if (is_inner_or_tb and inner_crossing_rule == "warn")
                    else "error"
                )
                issues.append(
                    Issue(
                        severity=sev,
                        code="VOICE_CROSSING",
                        measure=sl.measure,
                        beat=sl.beat,
                        offset=sl.offset,
                        voices=[hi_v, lo_v],
                        message=f"성부 교차: {hi_v}({p[hi_v].nameWithOctave}) < {lo_v}({p[lo_v].nameWithOctave})",
                        short_label=f"교차({hi_v}-{lo_v})",
                    )
                )

        # Spacing (S-A, A-T <= 12 semitones)
        for hi_v, lo_v in (("S", "A"), ("A", "T")):
            if p[hi_v] is not None and p[lo_v] is not None:
                gap = p[hi_v].midi - p[lo_v].midi
                if gap > 12:
                    issues.append(
                        Issue(
                            severity="error",
                            code="SPACING",
                            measure=sl.measure,
                            beat=sl.beat,
                            offset=sl.offset,
                            voices=[hi_v, lo_v],
                            message=f"성부 간격 초과 ({hi_v}-{lo_v}: {gap}반음 > 1옥타브)",
                            short_label=f"간격({hi_v}-{lo_v})",
                        )
                    )

        # Leading tone doubling check (on dominant-function chords, using local key)
        sl_key = sl.local_key_obj or key_obj
        sl_lt_pc = (sl_key.tonic.pitchClass - 1) % 12
        if sl.function == "D" and "/" not in sl.base_chord_symbol:
            lt_voices = [v for v in VOICES if p[v] is not None and p[v].pitchClass == sl_lt_pc]
            if len(lt_voices) >= 2:
                issues.append(
                    Issue(
                        severity="error",
                        code="DOUBLED_LEADING_TONE",
                        measure=sl.measure,
                        beat=sl.beat,
                        offset=sl.offset,
                        voices=lt_voices,
                        message=f"이끔음 중복 ({', '.join(lt_voices)})",
                        short_label="이끔음중복",
                    )
                )

        # Scope check
        if not sl.in_scope:
            issues.append(
                Issue(
                    severity="error" if style == "textbook-strict" else "warning",
                    code="OUT_OF_SCOPE",
                    measure=sl.measure,
                    beat=sl.beat,
                    offset=sl.offset,
                    voices=["B"],
                    message=sl.scope_reason,
                    short_label="범위외화음",
                )
            )

        # 6/4 chord usage check (skip repeated identical 6/4 slices and NCT-created 6/4 illusions)
        if sl.inversion == 2 and not sl.base_chord_symbol.endswith("7") and not sl.is_nct_ornament:
            prev_idx = idx - 1
            while prev_idx >= 0 and slices[prev_idx].roman_figure == sl.roman_figure:
                prev_idx -= 1
            prev_sl = slices[prev_idx] if prev_idx >= 0 else None

            next_idx = idx + 1
            while next_idx < len(slices) and slices[next_idx].roman_figure == sl.roman_figure:
                next_idx += 1
            next_sl = slices[next_idx] if next_idx < len(slices) else None

            valid_64 = False

            # Cadential 6/4: I64/i64 (possibly prolonged) -> V/V7
            if (
                "cadential" in allow_64_types
                and sl.base_chord_symbol in ("I", "i")
                and next_sl is not None
                and next_sl.base_chord_symbol in ("V", "V7")
            ):
                valid_64 = True

            # Passing 6/4: bass moves by step in same direction
            if (
                "passing" in allow_64_types
                and prev_sl is not None
                and next_sl is not None
                and prev_sl.pitches["B"] is not None
                and sl.pitches["B"] is not None
                and next_sl.pitches["B"] is not None
            ):
                d1 = sl.pitches["B"].midi - prev_sl.pitches["B"].midi
                d2 = next_sl.pitches["B"].midi - sl.pitches["B"].midi
                if abs(d1) in (1, 2) and abs(d2) in (1, 2) and (d1 * d2 > 0):
                    valid_64 = True

            # Pedal 6/4: bass stays the same before and after
            if (
                "pedal" in allow_64_types
                and prev_sl is not None
                and next_sl is not None
                and prev_sl.pitches["B"] is not None
                and sl.pitches["B"] is not None
                and next_sl.pitches["B"] is not None
                and prev_sl.pitches["B"].midi == sl.pitches["B"].midi == next_sl.pitches["B"].midi
            ):
                valid_64 = True

            # Arpeggiated 6/4: bass arpeggiates within the same chord (root/3rd -> 5th -> root/3rd)
            if "arpeggiated" in allow_64_types and sl.root_pc is not None:
                same_prev = (
                    prev_sl is not None
                    and prev_sl.base_chord_symbol == sl.base_chord_symbol
                    and prev_sl.root_pc == sl.root_pc
                )
                same_next = (
                    next_sl is not None
                    and next_sl.base_chord_symbol == sl.base_chord_symbol
                    and next_sl.root_pc == sl.root_pc
                )
                if same_prev or same_next:
                    valid_64 = True

            if not valid_64:
                issues.append(
                    Issue(
                        severity="error",
                        code="INVALID_64_CHORD",
                        measure=sl.measure,
                        beat=sl.beat,
                        offset=sl.offset,
                        voices=["B"],
                        message=f"부적절한 6/4 화음 사용 ({sl.roman_figure}): 종지적·경과적·보조적 용법에 맞지 않음",
                        short_label="6/4용법",
                    )
                )

    # 2. Adjacent transition checks (voice leading, parallels, hidden 5/8, resolutions)
    for idx in range(len(slices) - 1):
        prev_sl = slices[idx]
        curr_sl = slices[idx + 1]

        # Skip phrase boundaries ONLY after a fermata chord (prev -> next phrase start)
        # or across a 4-voice total rest. Do NOT skip approaching a fermata cadence.
        if prev_sl.has_fermata or prev_sl.is_total_rest_after:
            continue

        p1 = prev_sl.pitches
        p2 = curr_sl.pitches

        # Voice overlap
        for hi_v, lo_v in (("S", "A"), ("A", "T"), ("T", "B")):
            if p1[hi_v] and p2[lo_v] and p2[lo_v].midi > p1[hi_v].midi:
                issues.append(
                    Issue(
                        severity="error" if style == "textbook-strict" else "warning",
                        code="VOICE_OVERLAP",
                        measure=curr_sl.measure,
                        beat=curr_sl.beat,
                        offset=curr_sl.offset,
                        voices=[hi_v, lo_v],
                        message=f"성부 침범: {lo_v}({p2[lo_v].nameWithOctave})가 이전 {hi_v}({p1[hi_v].nameWithOctave})를 초과",
                        short_label=f"침범({hi_v}-{lo_v})",
                    )
                )
            if p1[lo_v] and p2[hi_v] and p2[hi_v].midi < p1[lo_v].midi:
                issues.append(
                    Issue(
                        severity="error" if style == "textbook-strict" else "warning",
                        code="VOICE_OVERLAP",
                        measure=curr_sl.measure,
                        beat=curr_sl.beat,
                        offset=curr_sl.offset,
                        voices=[hi_v, lo_v],
                        message=f"성부 침범: {hi_v}({p2[hi_v].nameWithOctave})가 이전 {lo_v}({p1[lo_v].nameWithOctave}) 아래로 하강",
                        short_label=f"침범({hi_v}-{lo_v})",
                    )
                )

        # Melodic augmented 2nd / augmented 4th
        for v in VOICES:
            if p1[v] is None or p2[v] is None or p1[v].midi == p2[v].midi:
                continue
            mel_iv = interval.Interval(p1[v], p2[v])
            if mel_iv.simpleName in ("A2", "A4"):
                issues.append(
                    Issue(
                        severity="error",
                        code="AUGMENTED_MELODY",
                        measure=curr_sl.measure,
                        beat=curr_sl.beat,
                        offset=curr_sl.offset,
                        voices=[v],
                        message=f"{v} 성부 선율 증음정 진행 ({p1[v].nameWithOctave} → {p2[v].nameWithOctave}, {mel_iv.simpleName})",
                        short_label=f"{mel_iv.simpleName}({v})",
                    )
                )

        # Pairwise checks: parallel 5/8, contrary 5/8, hidden 5/8, dim5 -> P5
        for v_hi, v_lo in VOICE_PAIRS:
            if not (p1[v_hi] and p1[v_lo] and p2[v_hi] and p2[v_lo]):
                continue
            # Skip repeated identical chord pitch pair
            if p1[v_hi].midi == p2[v_hi].midi and p1[v_lo].midi == p2[v_lo].midi:
                continue

            iv_prev = _interval_name(p1[v_lo], p1[v_hi])
            iv_curr = _interval_name(p2[v_lo], p2[v_hi])
            motion = _motion_type(p1[v_hi], p2[v_hi], p1[v_lo], p2[v_lo])
            is_outer = (v_hi, v_lo) == ("S", "B")

            # Parallel 5th / 8ve (unison)
            if motion == "similar":
                if iv_prev == "P5" and iv_curr == "P5":
                    issues.append(
                        Issue(
                            severity="error",
                            code="PARALLEL_5TH",
                            measure=curr_sl.measure,
                            beat=curr_sl.beat,
                            offset=curr_sl.offset,
                            voices=[v_hi, v_lo],
                            message=f"병행 5도 ({v_hi}-{v_lo})",
                            short_label=f"P5({v_hi}-{v_lo})",
                        )
                    )
                elif iv_prev in ("P1", "P8") and iv_curr in ("P1", "P8"):
                    issues.append(
                        Issue(
                            severity="error",
                            code="PARALLEL_8VE",
                            measure=curr_sl.measure,
                            beat=curr_sl.beat,
                            offset=curr_sl.offset,
                            voices=[v_hi, v_lo],
                            message=f"병행 8도/동음 ({v_hi}-{v_lo})",
                            short_label=f"P8({v_hi}-{v_lo})",
                        )
                    )
                elif iv_prev == "d5" and iv_curr == "P5":
                    issues.append(
                        Issue(
                            severity="error" if is_outer else "warning",
                            code="UNEQUAL_5TH",
                            measure=curr_sl.measure,
                            beat=curr_sl.beat,
                            offset=curr_sl.offset,
                            voices=[v_hi, v_lo],
                            message=f"감5도 → 완전5도 진행 ({v_hi}-{v_lo})",
                            short_label=f"d5-P5({v_hi}-{v_lo})",
                        )
                    )
                elif iv_curr in ("P5", "P1", "P8"):
                    # Hidden / Direct 5th or 8ve
                    # Exempt within the exact same chord (inversion / voicing change, e.g., I -> I6)
                    same_chord_here = (
                        prev_sl.base_chord_symbol == curr_sl.base_chord_symbol
                        and prev_sl.root_pc is not None
                        and prev_sl.root_pc == curr_sl.root_pc
                    )
                    if same_chord_here:
                        continue

                    kind = "5도" if iv_curr == "P5" else "8도"
                    short_k = "H5" if iv_curr == "P5" else "H8"
                    s_diff = p2[v_hi].midi - p1[v_hi].midi
                    b_diff = p2[v_lo].midi - p1[v_lo].midi
                    upper_step = abs(s_diff) <= 2

                    # Classical/Bach idiomatic hidden 5th: bass steps down (e.g., IV6/iv6 -> V)
                    # while soprano descends by a 3rd into P5
                    is_idiomatic_hidden_5th = (
                        is_outer
                        and iv_curr == "P5"
                        and style in ("classical", "bach-chorale")
                        and (-2 <= b_diff < 0)
                        and (-4 <= s_diff <= -3)
                    )

                    if is_outer:
                        outer_rule = rules_cfg.get("hidden_5_8_outer", "soprano-step-only")
                        if outer_rule == "strict" or (
                            outer_rule == "soprano-step-only"
                            and not upper_step
                            and not is_idiomatic_hidden_5th
                        ):
                            issues.append(
                                Issue(
                                    severity="error",
                                    code="HIDDEN_5_8_OUTER",
                                    measure=curr_sl.measure,
                                    beat=curr_sl.beat,
                                    offset=curr_sl.offset,
                                    voices=[v_hi, v_lo],
                                    message=f"외성 은복(숨은) {kind} ({v_hi}-{v_lo}, 소프라노 도약)",
                                    short_label=f"{short_k}(S-B)",
                                )
                            )
                    else:
                        inner_rule = rules_cfg.get("hidden_5_8_inner", "warn")
                        if inner_rule in ("strict", "warn") and not upper_step:
                            issues.append(
                                Issue(
                                    severity="error" if inner_rule == "strict" else "warning",
                                    code="HIDDEN_5_8_INNER",
                                    measure=curr_sl.measure,
                                    beat=curr_sl.beat,
                                    offset=curr_sl.offset,
                                    voices=[v_hi, v_lo],
                                    message=f"내성 은복(숨은) {kind} ({v_hi}-{v_lo})",
                                    short_label=f"{short_k}({v_hi}-{v_lo})",
                                )
                            )

            # Contrary 5th / 8ve
            elif motion == "contrary":
                if iv_prev == "P5" and iv_curr == "P5":
                    issues.append(
                        Issue(
                            severity="error",
                            code="CONTRARY_5TH",
                            measure=curr_sl.measure,
                            beat=curr_sl.beat,
                            offset=curr_sl.offset,
                            voices=[v_hi, v_lo],
                            message=f"반진행 5도 ({v_hi}-{v_lo})",
                            short_label=f"C5({v_hi}-{v_lo})",
                        )
                    )
                elif iv_prev in ("P1", "P8") and iv_curr in ("P1", "P8"):
                    issues.append(
                        Issue(
                            severity="error" if style == "textbook-strict" else "warning",
                            code="CONTRARY_8VE",
                            measure=curr_sl.measure,
                            beat=curr_sl.beat,
                            offset=curr_sl.offset,
                            voices=[v_hi, v_lo],
                            message=f"반진행 8도 ({v_hi}-{v_lo})",
                            short_label=f"C8({v_hi}-{v_lo})",
                        )
                    )

        # Leading tone resolution (D -> T, excluding circle-of-5ths sequence viio -> iii/III and applied chords)
        prev_key = prev_sl.local_key_obj or key_obj
        prev_lt_pc = (prev_key.tonic.pitchClass - 1) % 12
        prev_tonic_pc = prev_key.tonic.pitchClass
        prev_dom_pc = (prev_key.tonic.pitchClass + 7) % 12

        is_sequence_viio_to_iii = (
            prev_sl.base_chord_symbol in ("viio", "viio7", "viiø7")
            and curr_sl.base_chord_symbol in ("iii", "III")
        )
        if (
            prev_sl.function == "D"
            and curr_sl.function == "T"
            and "/" not in prev_sl.base_chord_symbol
            and not is_sequence_viio_to_iii
        ):
            allow_frustrated = bool(rules_cfg.get("allow_inner_lt_frustrated", False)) or (
                style in ("classical", "bach-chorale")
            )
            for v in VOICES:
                if p1[v] is None or p2[v] is None:
                    continue
                if p1[v].pitchClass == prev_lt_pc:
                    step_up_to_tonic = (p2[v].pitchClass == prev_tonic_pc) and (0 < p2[v].midi - p1[v].midi <= 2)
                    if not step_up_to_tonic:
                        is_inner = v in ("A", "T")
                        is_frustrated = is_inner and p2[v].pitchClass == prev_dom_pc and (p1[v].midi - p2[v].midi in (3, 4))
                        if is_frustrated and allow_frustrated:
                            issues.append(
                                Issue(
                                    severity="warning",
                                    code="FRUSTRATED_LEADING_TONE",
                                    measure=curr_sl.measure,
                                    beat=curr_sl.beat,
                                    offset=curr_sl.offset,
                                    voices=[v],
                                    message=f"내성 이끔음 하행 해결({v}: 7→5, 바흐/고전파 종지 조건부 허용)",
                                    short_label=f"LT하행({v})",
                                )
                            )
                        else:
                            issues.append(
                                Issue(
                                    severity="error",
                                    code="UNRESOLVED_LEADING_TONE",
                                    measure=curr_sl.measure,
                                    beat=curr_sl.beat,
                                    offset=curr_sl.offset,
                                    voices=[v],
                                    message=f"이끔음 미해결 ({v}: {p1[v].nameWithOctave} → {p2[v].nameWithOctave})",
                                    short_label=f"LT미해결({v})",
                                )
                            )

        # Dominant 9th resolution (9th must resolve down by step)
        if prev_sl.base_chord_symbol == "V9" and not same_chord_inversion_change:
            ninth_pcs = {(prev_key.tonic.pitchClass + 8) % 12, (prev_key.tonic.pitchClass + 9) % 12}
            for v in VOICES:
                if p1[v] is None or p2[v] is None:
                    continue
                if p1[v].pitchClass in ninth_pcs:
                    diff = p2[v].midi - p1[v].midi
                    if diff not in (0, -1, -2):
                        issues.append(
                            Issue(
                                severity="error",
                                code="UNRESOLVED_9TH",
                                measure=curr_sl.measure,
                                beat=curr_sl.beat,
                                offset=curr_sl.offset,
                                voices=[v],
                                message=f"속9화음 제9음 미해결 ({v}: {p1[v].nameWithOctave} → {p2[v].nameWithOctave}, 하행 순차 필요)",
                                short_label=f"9음미해결({v})",
                            )
                        )

        # Chordal 7th resolution (e.g., V7 -> I/vi)
        # Defer resolution check if staying on the same chord (e.g., V7 -> V65 / V42 inversion change).
        same_chord_inversion_change = (
            prev_sl.base_chord_symbol == curr_sl.base_chord_symbol
            and prev_sl.root_pc is not None
            and prev_sl.root_pc == curr_sl.root_pc
        )
        if (
            prev_sl.base_chord_symbol.endswith("7")
            and prev_sl.chord_obj is not None
            and not same_chord_inversion_change
            and not prev_sl.is_nct_ornament
        ):
            seventh_pitch = prev_sl.chord_obj.seventh
            # Idiomatic exception: V43 -> I6/i6 with bass stepping up allows 7th to step up (4->5)
            is_v43_to_i6 = (
                prev_sl.base_chord_symbol == "V7"
                and prev_sl.inversion == 2
                and curr_sl.base_chord_symbol in ("I", "i")
                and curr_sl.inversion == 1
                and p1["B"] is not None
                and p2["B"] is not None
                and (0 < p2["B"].midi - p1["B"].midi <= 2)
            )
            if seventh_pitch is not None:
                for v in VOICES:
                    if p1[v] is None or p2[v] is None:
                        continue
                    if p1[v].pitchClass == seventh_pitch.pitchClass:
                        diff = p2[v].midi - p1[v].midi
                        # Must step down (1-2 semitones), stay as common tone, or step up in V43->I6
                        valid_res = diff in (0, -1, -2) or (is_v43_to_i6 and diff in (1, 2))
                        if not valid_res:
                            issues.append(
                                Issue(
                                    severity="error",
                                    code="UNRESOLVED_7TH",
                                    measure=curr_sl.measure,
                                    beat=curr_sl.beat,
                                    offset=curr_sl.offset,
                                    voices=[v],
                                    message=f"7화음 제7음 미해결 ({v}: {p1[v].nameWithOctave} → {p2[v].nameWithOctave}, 하행 순차 필요)",
                                    short_label=f"7음미해결({v})",
                                )
                            )

        # Functional retrogression (D -> PD)
        if rules_cfg.get("check_functional_retrogression", True):
            if prev_sl.function == "D" and curr_sl.function == "PD":
                issues.append(
                    Issue(
                        severity="warning",
                        code="FUNCTIONAL_RETROGRESSION",
                        measure=curr_sl.measure,
                        beat=curr_sl.beat,
                        offset=curr_sl.offset,
                        voices=["B"],
                        message=f"화성 기능 역행 (D → PD: {prev_sl.roman_figure} → {curr_sl.roman_figure})",
                        short_label="기능역행",
                    )
                )

        # Harmonic syncopation (weak -> strong beat with identical Roman figure & inversion)
        if rules_cfg.get("check_harmonic_syncopation", True):
            if (
                curr_sl.measure > prev_sl.measure
                and curr_sl.beat == 1.0
                and prev_sl.roman_figure == curr_sl.roman_figure
                and prev_sl.roman_figure != "?"
            ):
                issues.append(
                    Issue(
                        severity="warning",
                        code="HARMONIC_SYNCOPATION",
                        measure=curr_sl.measure,
                        beat=curr_sl.beat,
                        offset=curr_sl.offset,
                        voices=["B"],
                        message=f"당김음 화성 (약박→마디 강박 동일 화성 정체: {curr_sl.roman_figure})",
                        short_label="화성정체",
                    )
                )

    errors = [i for i in issues if i.severity == "error"]
    warnings = [i for i in issues if i.severity == "warning"]

    return {
        "score_path": str(score_path),
        "profile_id": profile.get("id", "unknown"),
        "profile_name": profile.get("name", ""),
        "style": style,
        "key": str(key_obj),
        "parse_warnings": parse_warnings,
        "summary": {
            "slice_count": len(slices),
            "error_count": len(errors),
            "warning_count": len(warnings),
            "passed": len(errors) == 0,
        },
        "progression": [
            {
                "index": sl.index,
                "measure": sl.measure,
                "beat": sl.beat,
                "offset": sl.offset,
                "roman": sl.roman_figure,
                "local_key": sl.local_key,
                "function": sl.function,
                "in_scope": sl.in_scope,
                "nct": sl.nct_tags,
                "notes": {v: (sl.pitches[v].nameWithOctave if sl.pitches[v] else None) for v in VOICES},
            }
            for sl in slices
        ],
        "issues": [asdict(i) for i in issues],
    }


def _print_summary(report: Dict[str, Any]) -> None:
    s = report["summary"]
    print(f"=== Harmony Check Report ===")
    print(f"File    : {report['score_path']}")
    print(f"Key     : {report['key']}")
    print(f"Profile : {report['profile_name']} ({report['profile_id']}) | Style: {report['style']}")
    print(f"Result  : {'PASS' if s['passed'] else 'FAIL'} (Errors: {s['error_count']}, Warnings: {s['warning_count']})")
    print()
    print("[Progression]")
    prog_str = " | ".join(
        f"m{p['measure']}.{int(p['beat'])}:{p['roman']}({p['function']})"
        for p in report["progression"]
    )
    print(f"  {prog_str}")
    print()
    if not report["issues"]:
        print("[Issues] None! 모든 규칙 검사를 통과했습니다.")
        return
    print("[Issues]")
    for idx, iss in enumerate(report["issues"], 1):
        tag = "ERR " if iss["severity"] == "error" else "WARN"
        voices = ",".join(iss["voices"])
        print(f"  {idx:2d}. [{tag}] m{iss['measure']} b{iss['beat']} ({voices}) - {iss['message']}")


def main() -> int:
    parser = argparse.ArgumentParser(description="4-part harmony rule checker")
    parser.add_argument("score", help="Path to MusicXML / MXL / MIDI score")
    parser.add_argument("--profile", default=None, help="Path to YAML scope profile")
    parser.add_argument(
        "--style",
        choices=["textbook-strict", "bach-chorale", "classical"],
        default=None,
        help="Override target style",
    )
    parser.add_argument("--key", default=None, help="Override key (e.g., 'C', 'a', 'Bb')")
    parser.add_argument("--json-out", default=None, help="Optional path to save JSON report")
    args = parser.parse_args()

    report = check_score(
        score_path=args.score,
        profile_path=args.profile,
        style_override=args.style,
        key_override=args.key,
    )

    if args.json_out:
        out_path = Path(args.json_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    _print_summary(report)
    return 0 if report["summary"]["passed"] else 2


if __name__ == "__main__":
    sys.exit(main())
