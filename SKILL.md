---
name: harmony-practice
description: 4성부 화성학 실습(소프라노 선율 화성화, 베이스/숫자저음 문제, 바흐 코랄, 18~19세기 모차르트·베토벤 고전파) 점검 및 음악적 피드백 스킬. MusicXML/MIDI/텍스트 악보를 Python(music21) 스크립트로 정밀 검사(병행·은복 5·8도, 성부 간격/교차, 해결, 단원별 허용 범위, 비화성음, 국소 전조)하고, 첨삭 악보 및 자기검증을 통과한 대안 악보를 생성한다.
---

# Harmony Practice Coach (4성부 화성학 실습 스킬)

이 스킬은 **결정론적 규칙 검사(Python `music21`)**와 **음악적·양식적 코칭(레퍼런스 + LLM)**을 결합해 4성부 화성학 과제를 첨삭합니다.

## 절대 원칙

1. **음정·병행·은복 5·8도는 절대 머릿속(LLM 추론)으로만 판정하지 않는다.** 반드시 `scripts/check_rules.py`를 실행해 JSON 진단 결과를 근거로 삼는다.
2. **단원별 허용 범위(Scope Profile)를 엄수한다.** 사용자가 지정한 프로파일(예: `02-triads-inversions.yaml`, `03-dominant7.yaml`) 밖의 화성이나 비화성음을 대안으로 추천하지 않는다.
3. **자기 검증 루프(Self-Check Loop) 의무화:** 수정안이나 양식 추천안 악보(`*_suggested.musicxml`)를 생성할 때는 반드시 `scripts/build_score.py`로 MusicXML을 만든 뒤 `scripts/check_rules.py`를 다시 돌려 **`error_count == 0`**을 확인한 결과만 사용자에게 제시한다. 오류가 남으면 수정 후 재검증한다(최대 3회).
4. **주어진 정선율(Cantus Firmus) 보존 원칙:**
   - **소프라노 문제:** 주어진 **소프라노 선율**의 음높이와 리듬을 절대 변경하지 않는다. (베이스·내성 수정 및 화성 선택 코칭)
   - **베이스 문제 (주어진 베이스 / 숫자저음):** 주어진 **베이스 선율**(및 숫자저음 지정 화성)의 음높이와 리듬을 절대 변경하지 않는다. (상3성 수정 및 **소프라노 선율성·외성 반진행** 코칭)
5. **전조·비화성음 범위 안내:** `04-secondary-mod.yaml`, `05-bach-chorale.yaml`, `06-chromatic-advanced.yaml`은 비화성음(`PT/NT/ANT/SUS`) 및 국소 전조 추적을 지원한다. 기초 프로파일(`01`~`03`)에 비화성음이 포함된 악보가 들어오면 단원 범위 초과 여부를 명확히 구분해 안내한다.

---

## 표준 워크플로우

### 1단계: 입력과 조건 확인
사용자에게 다음 4가지를 파악한다(명시되지 않았으면 기본값을 안내하고 진행):
- **입력 악보:** `.musicxml` / `.mxl` / `.mid` 파일 경로, 또는 간편 4성부 텍스트 표기
- **과제 유형:** `soprano` (소프라노 문제, 기본) | `bass` (베이스/숫자저음 문제) | `free` (자유 4성부)
- **단원 프로파일(`--profile`):** 기본값 `profiles/03-dominant7.yaml` (백병동 초급 3~4장 / 샬랑 1권 수준)
- **목표 양식(`--style`):** `textbook-strict` (교과서 엄격) | `bach-chorale` (바흐 코랄) | `classical` (18~19세기 모차르트·베토벤 고전파)

텍스트 입력만 받은 경우 먼저 `scripts/build_score.py`로 임시 `.musicxml`을 생성한다.

### 2단계: Python 정밀 규칙 검사 실행
```bash
python scripts/check_rules.py <input.musicxml> \
  --profile profiles/<profile>.yaml \
  --style <style> \
  --json-out <output_report.json>
```

### 3단계: 빨간 펜 첨삭 악보 생성
```bash
python scripts/annotate_score.py <input.musicxml> \
  --report <output_report.json> \
  --out <input_annotated.musicxml>
```
- 빨강(`#D32F2F`): 치명적 규칙 위반 (`error`)
- 주황(`#F57C00`): 교과서 엄격 경고 또는 양식 주의 (`warning`)
- 베이스 아래: 로마숫자(RN) 분석 자동 기입

### 4단계: 음악적·양식적 피드백 및 대안 악보 생성
검사 결과 JSON과 아래 레퍼런스를 대조하여 피드백을 작성한다:
- 공통 규칙·예외: `references/voice-leading-rules.md`
- 바흐 코랄 모드: `references/style-bach-chorale.md`
- 고전파 모드: `references/style-classical.md`
- 소프라노 화성화 전략: `references/soprano-harmonization.md`
- 베이스/숫자저음 실습 전략: `references/bass-harmonization.md`

사용자가 대안 악보를 원하거나 수정이 필요한 경우:
1. 현재 프로파일의 `allowed_chords`·`allowed_inversions` 범위 안에서 대안 4성부 텍스트를 작성한다.
2. `scripts/build_score.py`로 `<input_suggested.musicxml>`을 생성한다.
3. `scripts/check_rules.py`로 재검증해 `error_count == 0`을 확인한다.

---

## 출력 포맷 (사용자에게 보여줄 형식)

1. **요약 진단표:** 총 오류(`Error`) / 경고(`Warning`) 건수 + 마디·박자·성부별 목록
2. **화성 기능 & 진행 분석:** 마디별 로마숫자 흐름(`T → PD → D → T`), 종지, 화성 리듬, 베이스 선율성 평가
3. **양식 피드백 (바흐 / 고전파 / 교과서 기준):** 규칙은 맞지만 양식적으로 어색한 지점과 개선 방향
4. **범위 내 대안 제안 (최대 2안):**
   - **최소 수정안:** 사용자의 화성 의도를 살리면서 오류만 교정
   - **양식 추천안:** 선택한 시대 어법에 맞춘 리보이싱 또는 대리화음 제안
5. **생성된 악보 파일 링크:** `*_annotated.musicxml`, `*_suggested.musicxml`
