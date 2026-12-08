"""Core utilities for parsing 4-part SATB scores, loading scope profiles,
and performing scope-aware Roman numeral analysis using music21.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml
from music21 import chord, converter, expressions, key, note, pitch, roman, stream

VOICES = ("S", "A", "T", "B")

VOCAL_RANGES = {
    "S": (pitch.Pitch("C4").midi, pitch.Pitch("A5").midi),
    "A": (pitch.Pitch("F3").midi, pitch.Pitch("D5").midi),
    "T": (pitch.Pitch("C3").midi, pitch.Pitch("A4").midi),
    "B": (pitch.Pitch("E2").midi, pitch.Pitch("E4").midi),
}

# Functional mapping for diatonic Roman numeral figures (base figure)
# Note: bVII (subtonic) is kept distinct from viio (dominant leading-tone triad).
FUNCTION_MAP = {
    "I": "T",
    "i": "T",
    "vi": "T",
    "VI": "T",
    "bVI": "T",
    "iii": "T",
    "III": "T",
    "bVII": "T",
    "IV": "PD",
    "iv": "PD",
    "ii": "PD",
    "iio": "PD",
    "ii7": "PD",
    "iiø7": "PD",
    "IV7": "PD",
    "iv7": "PD",
    "bII": "PD",
    "It+": "PD",
    "It+6": "PD",
    "Fr+": "PD",
    "Fr+43": "PD",
    "Ger+": "PD",
    "Ger65": "PD",
    "V": "D",
    "V+": "D",
    "V7": "D",
    "V9": "D",
    "viio": "D",
    "viio7": "D",
    "viiø7": "D",
}


@dataclass
class VerticalSlice:
    index: int
    offset: float
    measure: int
    beat: float
    beat_strength: float
    pitches: Dict[str, Optional[pitch.Pitch]]
    note_objs: Dict[str, Optional[note.Note]] = field(default_factory=dict)
    roman_figure: str = "?"
    base_chord_symbol: str = "?"
    inversion: Optional[int] = None
    root_pc: Optional[int] = None
    function: str = "OTHER"
    in_scope: bool = True
    scope_reason: str = ""
    chord_obj: Optional[chord.Chord] = None
    has_fermata: bool = False
    is_total_rest_after: bool = False
    nct_tags: Dict[str, str] = field(default_factory=dict)  # e.g., {"A": "PT", "S": "SUS"}
    is_nct_ornament: bool = False
    local_key: Optional[str] = None
    local_key_obj: Optional[key.Key] = None


def load_profile(profile_path: Optional[str]) -> Dict[str, Any]:
    """Load a YAML scope profile. Falls back to 03-dominant7 if omitted."""
    if not profile_path:
        default_path = Path(__file__).resolve().parent.parent / "profiles" / "03-dominant7.yaml"
        profile_path = str(default_path)
    with open(profile_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_score(score_path: str) -> stream.Score:
    """Parse MusicXML / MXL / MIDI into a music21 Score."""
    parsed = converter.parse(score_path)
    if isinstance(parsed, stream.Score):
        return parsed
    s = stream.Score()
    s.insert(0, parsed)
    return s


def detect_key(score: stream.Score, key_override: Optional[str] = None) -> key.Key:
    """Detect key from override, explicit KeySignature/Key, or Krumhansl analysis."""
    if key_override:
        return key.Key(key_override)
    explicit_keys = list(score.recurse().getElementsByClass(key.Key))
    if explicit_keys:
        return explicit_keys[0]
    ks_list = list(score.recurse().getElementsByClass(key.KeySignature))
    analyzed = score.analyze("key")
    if ks_list:
        ks = ks_list[0]
        major_k = ks.asKey("major")
        minor_k = ks.asKey("minor")
        if analyzed.tonicPitchNameWithCase in (
            major_k.tonicPitchNameWithCase,
            minor_k.tonicPitchNameWithCase,
        ):
            return analyzed
        return major_k if analyzed.mode == "major" else minor_k
    return analyzed


def _extract_events_from_monophonic(part_or_voice: stream.Stream) -> List[Tuple[float, float, note.Note]]:
    """Return list of (start_offset, end_offset, Note) for a single voice stream."""
    events: List[Tuple[float, float, note.Note]] = []
    flat = part_or_voice.flatten()
    for elem in flat.notes:
        start = float(elem.offset)
        end = start + float(elem.quarterLength)
        if isinstance(elem, note.Note):
            events.append((start, end, elem))
        elif isinstance(elem, chord.Chord) and elem.notes:
            top_n = max(elem.notes, key=lambda n: n.pitch.midi)
            events.append((start, end, top_n))
    return events


def _split_two_voice_staff(
    part: stream.Part, parse_warnings: List[str]
) -> Tuple[List[Tuple[float, float, note.Note]], List[Tuple[float, float, note.Note]]]:
    """Split a piano staff (RH or LH) into (upper_voice, lower_voice) event lists.

    Supports explicit MusicXML Voices (Voice 1/2) per measure as well as 2-note chordal
    notation. Does NOT duplicate single notes across both voices (prevents false P8),
    and emits a warning if 3+ note chords (e.g., 3+1 keyboard voicing) are encountered.
    """
    upper: List[Tuple[float, float, note.Note]] = []
    lower: List[Tuple[float, float, note.Note]] = []
    warned_triad = False
    warned_single = False

    measures = list(part.getElementsByClass(stream.Measure))
    if not measures:
        measures = [part]

    for m in measures:
        m_offset = float(m.offset) if isinstance(m, stream.Measure) else 0.0
        m_voices = list(m.voices) if hasattr(m, "voices") else []

        if len(m_voices) >= 2:
            voice_evts: List[List[Tuple[float, float, note.Note]]] = []
            for v in m_voices:
                evts: List[Tuple[float, float, note.Note]] = []
                for elem in v.notes:
                    start = m_offset + float(elem.offset)
                    end = start + float(elem.quarterLength)
                    if isinstance(elem, note.Note):
                        evts.append((start, end, elem))
                    elif isinstance(elem, chord.Chord) and elem.notes:
                        evts.append((start, end, max(elem.notes, key=lambda n: n.pitch.midi)))
                if evts:
                    voice_evts.append(evts)
            if len(voice_evts) >= 2:
                voice_evts.sort(
                    key=lambda evs: sum(n.pitch.midi for _, _, n in evs) / len(evs),
                    reverse=True,
                )
                upper.extend(voice_evts[0])
                lower.extend(voice_evts[1])
                continue

        # Fallback per measure: chordal notation (or single voice)
        source_elems = list(m.voices[0].notes) if len(m_voices) == 1 else list(m.notes)
        for elem in source_elems:
            start = m_offset + float(elem.offset)
            end = start + float(elem.quarterLength)
            if isinstance(elem, chord.Chord):
                if len(elem.notes) >= 3 and not warned_triad:
                    parse_warnings.append(
                        "피아노 2단 보표에서 3음 이상 화음(3+1 배치 등)이 감지되었습니다. "
                        "정확한 4성부 검사를 위해 4단 SATB 또는 Voice 1/2 분리를 권장합니다."
                    )
                    warned_triad = True
                if len(elem.notes) >= 2:
                    sorted_notes = sorted(elem.notes, key=lambda n: n.pitch.midi)
                    lower.append((start, end, sorted_notes[0]))
                    upper.append((start, end, sorted_notes[-1]))
                elif len(elem.notes) == 1:
                    upper.append((start, end, elem.notes[0]))
            elif isinstance(elem, note.Note):
                if not warned_single:
                    parse_warnings.append(
                        "피아노 2단 보표에서 단음(유니즌 또는 1성부)이 감지되었습니다. "
                        "자동 중복 복사를 생략했으며, Voice 1/2 분리를 권장합니다."
                    )
                    warned_single = True
                upper.append((start, end, elem))

    return upper, lower


def _get_active_note(
    events: List[Tuple[float, float, note.Note]], offset: float
) -> Tuple[Optional[note.Note], bool, float]:
    """Return (active_note, started_here, end_offset) for a voice at offset."""
    for start, end, n in events:
        if start <= offset + 1e-6 and offset < end - 1e-6:
            started_here = abs(start - offset) < 1e-4
            return n, started_here, end
    return None, False, offset


def _has_fermata(n_obj: Optional[note.Note]) -> bool:
    if n_obj is None:
        return False
    return any(isinstance(e, expressions.Fermata) for e in getattr(n_obj, "expressions", []))


def extract_satb_slices(
    score: stream.Score, parse_warnings: Optional[List[str]] = None
) -> List[VerticalSlice]:
    """Extract aligned vertical SATB slices from a 4-part SATB or 2-staff piano Score."""
    if parse_warnings is None:
        parse_warnings = []

    parts = list(score.parts)
    voice_events: Dict[str, List[Tuple[float, float, note.Note]]] = {}

    if len(parts) >= 4:
        for v_name, part in zip(VOICES, parts[:4]):
            voice_events[v_name] = _extract_events_from_monophonic(part)
    elif len(parts) == 2:
        s_ev, a_ev = _split_two_voice_staff(parts[0], parse_warnings)
        t_ev, b_ev = _split_two_voice_staff(parts[1], parse_warnings)
        voice_events = {"S": s_ev, "A": a_ev, "T": t_ev, "B": b_ev}
    else:
        raise ValueError(
            f"4단 SATB 또는 2단 피아노 대보표만 지원합니다. (현재 파트 수: {len(parts)})"
        )

    all_offsets = sorted(
        {round(start, 4) for evs in voice_events.values() for start, _, _ in evs}
    )

    ref_part = parts[0]
    slices: List[VerticalSlice] = []
    slice_max_ends: List[float] = []

    for idx, off in enumerate(all_offsets):
        note_objs: Dict[str, Optional[note.Note]] = {}
        pitches: Dict[str, Optional[pitch.Pitch]] = {}
        starting_notes: List[note.Note] = []
        max_end = off
        fermata_flag = False

        for v in VOICES:
            n_obj, started_here, end_off = _get_active_note(voice_events[v], off)
            note_objs[v] = n_obj
            pitches[v] = n_obj.pitch if n_obj is not None else None
            if n_obj is not None:
                if started_here:
                    starting_notes.append(n_obj)
                if end_off > max_end:
                    max_end = end_off
                if _has_fermata(n_obj):
                    fermata_flag = True

        if all(p is None for p in pitches.values()):
            continue

        # Measure & beat from a note that actually starts at `off` (accurate for sustained notes,
        # pickups/anacrusis, and time-signature changes). Fallback to Measure offset lookup.
        m_num = 1
        beat = 1.0
        beat_strength = 0.5
        anchor = starting_notes[0] if starting_notes else next(
            (n for n in note_objs.values() if n is not None), None
        )
        if anchor is not None and starting_notes:
            if anchor.measureNumber is not None:
                m_num = int(anchor.measureNumber)
            try:
                beat = float(anchor.beat)
                if math.isnan(beat):
                    beat = (off % 4.0) + 1.0
                beat_strength = float(anchor.beatStrength)
                if math.isnan(beat_strength):
                    beat_strength = 0.5
            except Exception:
                beat = 1.0
                beat_strength = 0.5
        else:
            # Fallback using music21 Measure lookup at offset
            try:
                b_val, m_obj = ref_part.beatAndMeasureFromOffset(off)
                if m_obj is not None and m_obj.number is not None:
                    m_num = int(m_obj.number)
                if b_val is not None:
                    beat = float(b_val)
            except Exception:
                if anchor is not None and anchor.measureNumber is not None:
                    m_num = int(anchor.measureNumber)

        slices.append(
            VerticalSlice(
                index=idx,
                offset=off,
                measure=m_num,
                beat=round(beat, 3),
                beat_strength=round(beat_strength, 3),
                pitches=pitches,
                note_objs=note_objs,
                has_fermata=fermata_flag,
            )
        )
        slice_max_ends.append(max_end)

    # Mark total rests (all 4 voices silent between slice i and slice i+1)
    for i in range(len(slices) - 1):
        if slice_max_ends[i] < slices[i + 1].offset - 1e-4:
            slices[i].is_total_rest_after = True

    return slices


def _normalize_base_symbol(rn_figure: str, mode: str = "major") -> str:
    """Normalize a music21 RomanNumeral figure into base chord symbol (e.g., I, ii, viio, V7).

    In minor keys, music21 outputs 'bVI' for the diatonic submediant (scale degree 6),
    which is normalized to 'VI' ONLY when mode == 'minor'. 'bVII' (subtonic) is kept
    distinct from 'viio' (leading-tone dominant) to prevent functional collision.
    In major keys, 'bVI' / 'bVII' (borrowed/modal mixture) are preserved as-is.
    """
    # Strip bracketed omission tags such as [no3], [no5]
    fig = re.sub(r"\[[^\]]+\]", "", rn_figure).replace("°", "o")

    if "/" in fig:
        parts = fig.split("/", 1)
        left = _normalize_base_symbol(parts[0], mode="major")
        return f"{left}/{parts[1]}"

    # Preserve augmented 6th chord symbols as-is
    for aug6 in ("Ger65", "Ger+", "Fr43", "Fr+", "It6", "It+"):
        if fig.startswith(aug6):
            return aug6

    is_seventh = any(tag in fig for tag in ("7", "65", "43", "42", "2"))
    # Allow leading accidentals (b, #) BEFORE Roman letters only; stop at figured-bass digits or trailing accidentals
    base = ""
    seen_roman = False
    for ch in fig:
        if not seen_roman and ch in "b#":
            base += ch
        elif ch in "IViv+oø":
            base += ch
            if ch in "IViv":
                seen_roman = True
        else:
            break

    if mode == "minor" and base == "bVI":
        base = "VI"

    if is_seventh and not base.endswith("7"):
        return f"{base}7"
    return base


def _match_v9_chord(ch: chord.Chord, key_obj: key.Key) -> bool:
    """Detect dominant 9th chord (V9, major or minor 9th, with or without 5th)."""
    pcs = {p.pitchClass for p in ch.pitches}
    t = key_obj.tonic.pitchClass
    dom = (t + 7) % 12
    lt = (t + 11) % 12
    sev = (t + 5) % 12
    maj9 = (t + 9) % 12
    min9 = (t + 8) % 12
    fifth = (t + 2) % 12
    # Must contain root(5), 3rd(7), 7th(4), and 9th(6 or b6); only 5th(2) may optionally be present
    if dom in pcs and lt in pcs and sev in pcs and (maj9 in pcs or min9 in pcs):
        allowed = {dom, lt, sev, maj9, min9, fifth}
        return pcs.issubset(allowed) and ch.bass().pitchClass == dom
    return False


def _match_secondary_chord(ch: chord.Chord, key_obj: key.Key) -> Optional[Tuple[str, str]]:
    """Detect applied dominant / leading-tone chords (V/x, V7/x including no-5th, viio7/x, viiø7/x)
    relative to diatonic scale-degree targets in key_obj.
    Returns (roman_figure, base_symbol) or None.
    """
    pcs = {p.pitchClass for p in ch.pitches}
    if len(pcs) < 3:
        return None
    t = key_obj.tonic.pitchClass
    is_minor = key_obj.mode == "minor"
    # Candidate target scale degrees (offset from tonic, Roman target label, target mode)
    if is_minor:
        targets = [
            (7, "V", "minor"),
            (5, "iv", "minor"),
            (3, "III", "major"),
            (8, "VI", "major"),
            (10, "VII", "major"),
        ]
    else:
        targets = [
            (7, "V", "major"),
            (2, "ii", "minor"),
            (5, "IV", "major"),
            (9, "vi", "minor"),
            (4, "iii", "minor"),
        ]

    bass_pc = ch.bass().pitchClass
    for semitones, target_label, _ in targets:
        tt = (t + semitones) % 12
        v_root = (tt + 7) % 12
        v_3rd = (tt + 11) % 12  # leading tone of target
        v_5th = (tt + 2) % 12
        v_7th = (tt + 5) % 12
        dim7_7th = (tt + 8) % 12
        hdim7_7th = (tt + 9) % 12

        # 1. V7/x (full or no-5th)
        if {v_root, v_3rd, v_7th}.issubset(pcs) and pcs.issubset({v_root, v_3rd, v_5th, v_7th}):
            inv_fig = {v_root: "7", v_3rd: "65", v_5th: "43", v_7th: "42"}.get(bass_pc, "7")
            return f"V{inv_fig}/{target_label}", f"V7/{target_label}"

        # 2. V/x triad
        if pcs == {v_root, v_3rd, v_5th}:
            inv_fig = {v_root: "", v_3rd: "6", v_5th: "64"}.get(bass_pc, "")
            return f"V{inv_fig}/{target_label}", f"V/{target_label}"

        # 3. viio7/x (fully diminished 7th on target leading tone)
        if pcs == {v_3rd, v_5th, v_7th, dim7_7th}:
            inv_fig = {v_3rd: "7", v_5th: "65", v_7th: "43", dim7_7th: "42"}.get(bass_pc, "7")
            return f"viio{inv_fig}/{target_label}", f"viio7/{target_label}"

        # 4. viiø7/x (half-diminished 7th on target leading tone)
        if pcs == {v_3rd, v_5th, v_7th, hdim7_7th}:
            inv_fig = {v_3rd: "7", v_5th: "65", v_7th: "43", hdim7_7th: "42"}.get(bass_pc, "7")
            return f"viiø{inv_fig}/{target_label}", f"viiø7/{target_label}"

        # 5. viio/x triad
        if pcs == {v_3rd, v_5th, v_7th}:
            inv_fig = {v_3rd: "", v_5th: "6", v_7th: "64"}.get(bass_pc, "")
            return f"viio{inv_fig}/{target_label}", f"viio/{target_label}"

    return None


def _is_dominant_to_tonic_in_key(
    ch1: chord.Chord, ch2: chord.Chord, candidate_key: key.Key
) -> bool:
    """Return True if ch1 -> ch2 forms a clear V(7)/viio7 -> I/i resolution in candidate_key."""
    t = candidate_key.tonic.pitchClass
    is_minor = candidate_key.mode == "minor"
    pcs1 = {p.pitchClass for p in ch1.pitches}
    pcs2 = {p.pitchClass for p in ch2.pitches}

    # ch2 must be tonic triad (I or i, root or 1st inv, 5th optional)
    t_3rd = (t + (3 if is_minor else 4)) % 12
    t_5th = (t + 7) % 12
    if not ({t, t_3rd}.issubset(pcs2) and pcs2.issubset({t, t_3rd, t_5th})):
        return False

    # ch1 must be V, V7 (no5 ok), or viio7 of candidate_key
    v_root = (t + 7) % 12
    lt = (t + 11) % 12
    v_5th = (t + 2) % 12
    v_7th = (t + 5) % 12
    dim7 = (t + 8) % 12
    is_v = {v_root, lt}.issubset(pcs1) and pcs1.issubset({v_root, lt, v_5th, v_7th})
    is_viio7 = {lt, v_5th, v_7th}.issubset(pcs1) and pcs1.issubset({lt, v_5th, v_7th, dim7})
    return is_v or is_viio7


def _assign_local_keys(
    slices: List[VerticalSlice], primary_key: key.Key, allow_modulation: bool
) -> None:
    """Assign local_key_obj per slice. When allow_modulation=True, detect clear modulations
    where an out-of-key V(7)/viio7 -> I/i cadence establishes a new tonic (including
    closely related and chromatic/enharmonic modulations like C major -> Ab major).
    """
    current_key = primary_key
    # Pre-build all 24 major/minor candidate keys
    tonic_names = ["C", "C#", "D", "E-", "E", "F", "F#", "G", "A-", "A", "B-", "B"]
    all_keys = [key.Key(n, "major") for n in tonic_names] + [key.Key(n, "minor") for n in tonic_names]

    # Build temporary chord objects for lookahead
    chords: List[Optional[chord.Chord]] = []
    for sl in slices:
        ap = [sl.pitches[v] for v in ("B", "T", "A", "S") if sl.pitches[v] is not None]
        chords.append(chord.Chord(ap) if len(ap) >= 2 else None)

    for i, sl in enumerate(slices):
        if allow_modulation and i + 1 < len(slices) and chords[i] is not None and chords[i + 1] is not None:
            ch1, ch2 = chords[i], chords[i + 1]
            # Check if ch1 is chromatic (contains a pitch outside current_key's diatonic scale)
            curr_scale_pcs = {p.pitchClass for p in current_key.pitches}
            ch1_pcs = {p.pitchClass for p in ch1.pitches}
            ch2_pcs = {p.pitchClass for p in ch2.pitches}
            has_chromatic_ch1 = not ch1_pcs.issubset(curr_scale_pcs)
            has_chromatic_ch2 = not ch2_pcs.issubset(curr_scale_pcs)

            # Trigger modulation ONLY when ch1 itself introduces a chromatic pitch
            # (e.g., new key's leading tone in V(7)/viio7) and ch2 leaves current_key or ends the phrase.
            # This prevents modal mixture I -> iv from false-triggering modulation to iv.
            is_end_cadence = (i + 1 == len(slices) - 1) or slices[i + 1].has_fermata
            if (
                not _is_dominant_to_tonic_in_key(ch1, ch2, current_key)
                and has_chromatic_ch1
                and (has_chromatic_ch2 or is_end_cadence)
            ):
                for cand in all_keys:
                    if cand.tonic.pitchClass == current_key.tonic.pitchClass and cand.mode == current_key.mode:
                        continue
                    if _is_dominant_to_tonic_in_key(ch1, ch2, cand):
                        current_key = cand
                        break

        sl.local_key_obj = current_key
        sl.local_key = str(current_key)


def analyze_slices_harmony(
    slices: List[VerticalSlice], key_obj: key.Key, profile: Dict[str, Any]
) -> None:
    """Populate Roman numeral, inversion, root pitch class, functional category, and scope validity."""
    allowed_triad_inv = set(profile.get("allowed_inversions", {}).get("triads", [0, 1, 2]))
    allowed_seventh_inv = set(profile.get("allowed_inversions", {}).get("sevenths", [0, 1, 2, 3]))
    allow_sec_dom = bool(profile.get("allow_secondary_dominants", False))
    allow_modulation = bool(profile.get("allow_modulation", False))

    _assign_local_keys(slices, key_obj, allow_modulation=allow_modulation)

    for sl in slices:
        cur_key = sl.local_key_obj or key_obj
        mode = "minor" if cur_key.mode == "minor" else "major"
        allowed_chords = set(profile.get("allowed_chords", {}).get(mode, []))

        active_pitches = [sl.pitches[v] for v in ("B", "T", "A", "S") if sl.pitches[v] is not None]
        if len(active_pitches) < 2:
            continue
        ch = chord.Chord(active_pitches)
        sl.chord_obj = ch
        try:
            sl.root_pc = ch.root().pitchClass
        except Exception:
            sl.root_pc = None

        # 1. Check Dominant 9th (V9, including no-5th) explicitly before generic music21 labeling
        if "V9" in allowed_chords and _match_v9_chord(ch, cur_key):
            sl.roman_figure = "V9"
            sl.base_chord_symbol = "V9"
            sl.inversion = 0
            sl.function = "D"
            sl.in_scope = True
            continue

        try:
            # First analyze diatonically so tonic I is never mislabeled as V/IV.
            rn = roman.romanNumeralFromChord(ch, cur_key, preferSecondaryDominants=False)
            base_diatonic = _normalize_base_symbol(rn.figure, mode=mode)
            sl.roman_figure = rn.figure
            sl.inversion = int(rn.inversion())
            sl.base_chord_symbol = base_diatonic

            # Only check secondary dominants / secondary dim7 when chromatic (outside allowed diatonic set)
            if allow_sec_dom and allowed_chords and base_diatonic not in allowed_chords:
                sec_match = _match_secondary_chord(ch, cur_key)
                if sec_match is not None:
                    sl.roman_figure, sl.base_chord_symbol = sec_match
                else:
                    rn_sec = roman.romanNumeralFromChord(ch, cur_key, preferSecondaryDominants=True)
                    if "/" in rn_sec.figure:
                        sl.roman_figure = rn_sec.figure
                        sl.base_chord_symbol = _normalize_base_symbol(rn_sec.figure, mode=mode)
        except Exception:
            sl.roman_figure = "?"
            sl.base_chord_symbol = "?"
            sl.inversion = None
            sl.in_scope = False
            sl.scope_reason = "화음을 인식할 수 없음 (비화성음 또는 비정상 구성음)"
            continue

        # Functional mapping (secondary dominants treated as applied D)
        if "/" in sl.base_chord_symbol:
            sl.function = "D"
        else:
            sl.function = FUNCTION_MAP.get(sl.base_chord_symbol, "OTHER")

        # Scope check
        if "/" in sl.base_chord_symbol:
            if not allow_sec_dom:
                sl.in_scope = False
                sl.scope_reason = f"현재 단원 프로파일에서 부속화음({sl.roman_figure}) 미허용"
            continue

        is_seventh = sl.base_chord_symbol.endswith("7")
        if allowed_chords and sl.base_chord_symbol not in allowed_chords:
            sl.in_scope = False
            sl.scope_reason = (
                f"허용 범위 밖 화음: {sl.roman_figure} "
                f"(허용: {', '.join(sorted(allowed_chords))})"
            )
            continue

        if is_seventh:
            if sl.inversion not in allowed_seventh_inv:
                sl.in_scope = False
                sl.scope_reason = f"현재 프로파일에서 7화음 {sl.inversion}전위({sl.roman_figure}) 미허용"
        else:
            if sl.inversion not in allowed_triad_inv:
                sl.in_scope = False
                sl.scope_reason = f"현재 프로파일에서 3화음 {sl.inversion}전위({sl.roman_figure}) 미허용"

    # Stage 2: Detect Non-Chord Tones (PT, NT, ANT, SUS) on ornamental / weak-beat slices
    detect_non_chord_tones(slices, key_obj, profile)


def detect_non_chord_tones(
    slices: List[VerticalSlice], key_obj: key.Key, profile: Dict[str, Any]
) -> None:
    """Identify melodic Non-Chord Tones (PT=Passing, NT=Neighbor, ANT=Anticipation, SUS=Suspension)
    and mark ornamental slices where a voice temporarily leaves the underlying harmony.
    """
    if len(slices) < 3:
        return

    mode = "minor" if key_obj.mode == "minor" else "major"
    allowed_chords = set(profile.get("allowed_chords", {}).get(mode, []))
    allow_nct = bool(profile.get("non_chord_tones", False))

    for i in range(1, len(slices) - 1):
        prev_sl = slices[i - 1]
        curr_sl = slices[i]
        next_sl = slices[i + 1]

        # Skip across phrase boundaries
        if prev_sl.has_fermata or prev_sl.is_total_rest_after:
            continue

        is_offbeat = (
            not math.isnan(curr_sl.beat)
            and abs(curr_sl.beat - round(curr_sl.beat)) > 1e-3
        )

        # Count how many voices actually changed pitch from prev_sl
        changed_voices = [
            v
            for v in VOICES
            if prev_sl.pitches[v] is not None
            and curr_sl.pitches[v] is not None
            and prev_sl.pitches[v].midi != curr_sl.pitches[v].midi
        ]

        # 1. Passing Tone (PT), Neighbor Tone (NT), Anticipation (ANT) on weak/sub-beat slices
        #    (at most 2 voices moving ornamentally while remaining voices hold the underlying chord)
        if is_offbeat and 1 <= len(changed_voices) <= 2:
            for v in changed_voices:
                p_prev = prev_sl.pitches[v]
                p_curr = curr_sl.pitches[v]
                p_next = next_sl.pitches[v]
                if not (p_prev and p_curr and p_next):
                    continue
                d1 = p_curr.midi - p_prev.midi
                d2 = p_next.midi - p_curr.midi

                # Passing tone: stepwise in the same direction
                if abs(d1) in (1, 2) and abs(d2) in (1, 2) and (d1 * d2 > 0):
                    curr_sl.nct_tags[v] = "PT"
                # Neighbor tone: step away and step back to original pitch
                elif abs(d1) in (1, 2) and p_prev.midi == p_next.midi:
                    curr_sl.nct_tags[v] = "NT"
                # Anticipation: moves early to next slice's pitch
                elif p_curr.midi == p_next.midi and p_curr.midi != p_prev.midi and abs(d1) <= 2:
                    curr_sl.nct_tags[v] = "ANT"

        # 2. Suspension (SUS): voice is held (prepared) from prev_sl across a stronger beat,
        #    then resolves down by step to next_sl while other voices already moved to the new chord.
        if not is_offbeat and 1 <= len(changed_voices) <= 3:
            held_voices = [
                v
                for v in VOICES
                if prev_sl.pitches[v] is not None
                and curr_sl.pitches[v] is not None
                and next_sl.pitches[v] is not None
                and prev_sl.pitches[v].midi == curr_sl.pitches[v].midi
            ]
            # Only consider suspension if next_sl is on a weaker/sub-beat or same bass holds
            same_bass_resolving = (
                curr_sl.pitches["B"] is not None
                and next_sl.pitches["B"] is not None
                and curr_sl.pitches["B"].midi == next_sl.pitches["B"].midi
            )
            if same_bass_resolving and held_voices:
                for v in held_voices:
                    if v == "B":
                        continue
                    d_res = next_sl.pitches[v].midi - curr_sl.pitches[v].midi
                    if d_res in (-1, -2):
                        # Check if removing this held note (or looking at next_sl) yields a cleaner chord
                        if not curr_sl.in_scope or curr_sl.inversion == 2 or curr_sl.base_chord_symbol.endswith("7"):
                            curr_sl.nct_tags[v] = "SUS"

        # Mark slice as ornamental NCT if tags were found and either:
        # (a) the slice is an offbeat passing/neighbor/anticipation, or
        # (b) a suspension was detected whose resolution slice (next_sl) is in scope.
        if curr_sl.nct_tags:
            if is_offbeat or ("SUS" in curr_sl.nct_tags.values() and next_sl.in_scope):
                curr_sl.is_nct_ornament = True
                if allow_nct:
                    curr_sl.in_scope = True
                    curr_sl.scope_reason = ""
                    # Re-check underlying chord without NCT voices if 3+ chord tones remain
                    chord_pitches = [
                        curr_sl.pitches[v]
                        for v in ("B", "T", "A", "S")
                        if curr_sl.pitches[v] is not None and v not in curr_sl.nct_tags
                    ]
                    if len(chord_pitches) >= 2 and allowed_chords:
                        try:
                            rn_clean = roman.romanNumeralFromChord(
                                chord.Chord(chord_pitches), key_obj, preferSecondaryDominants=False
                            )
                            clean_base = _normalize_base_symbol(rn_clean.figure, mode=mode)
                            if clean_base in allowed_chords:
                                curr_sl.base_chord_symbol = clean_base
                                curr_sl.function = FUNCTION_MAP.get(clean_base, curr_sl.function)
                        except Exception:
                            pass
