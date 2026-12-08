# 🎼 Harmony Practice Skill (`harmony-practice`)

> **4성부 화성학 실습(소프라노 선율 화성화 · 베이스/숫자저음 문제 · 바흐 코랄 · 18~19세기 모차르트/베토벤 고전파)을 위한 AI + Python 하이브리드 첨삭 스킬**

일반 AI(LLM)에 화성학 문제를 물어보면 음정 계산이나 병행·은복(숨은) 5·8도에서 잦은 계산 실수가 납니다. 반대로 단순 자동 채점기는 “규칙 위반 없음 = 100점”으로만 보아 음악적으로 어색한 진행을 잡아내지 못합니다.

**Harmony Practice Skill**은 두 방식을 결합했습니다.
1. **정밀 규칙 검사 (`music21` Python 엔진):** 병행·반진행·은복 5·8도, 성부 교차/침범/간격/음역, 증음정 선율, 이끔음·7음·9음 해결, 6/4 화음 용법, 비화성음(`PT`·`NT`·`ANT`·`SUS`), 국소 전조를 코드로 정확히 검출합니다.
2. **단원별 허용 범위(Scope Profile):** 백병동 『화성학』·앙리 샬랑(Challan)·스포소빈 과제집처럼 **“지금 배우는 단원에서 허용된 화성만”** 쓰도록 YAML 프로파일로 제어합니다.
3. **빨간 펜 첨삭 악보 출력 (MusicXML):** 오류가 난 음표를 **빨강/주황으로 색칠**하고, 오류 태그·비화성음 라벨·전조 표기·로마숫자를 직접 기입한 `*_annotated.musicxml`을 생성합니다. MuseScore에서 열면 바로 눈으로 보고 소리로 들을 수 있습니다.
4. **시대 양식 코칭 & 자기검증 루프:** 바흐 코랄풍 / 모차르트·베토벤 고전파풍 대안 악보를 제안할 때, AI가 만든 대안 악보를 **Python 검사기로 자동 재검증해 오류 0건(PASS)이 확인된 풀이만** 돌려줍니다.

---

## 📚 지원 범위 & 단원별 프로파일 선택표 (백병동 『화성학』 기준)

지금 풀고 있는 과제 단원에 맞는 프로파일(`profiles/*.yaml`)을 골라 사용하세요.

| 프로파일 파일 | 백병동 『화성학』 대응 단원 | 허용 화성 및 기능 |
| :--- | :--- | :--- |
| `01-triads-root.yaml` | **1편 2장 초반** (주3화음·부3화음 기본위치) | 3화음 기본위치만 허용 (전위·7화음 차단) |
| `02-triads-inversions.yaml` | **1편 2장 중·후반** (3화음 1·2전위, 종지) | 3화음 기본·1전위·2전위(종지/경과/보조 6/4) |
| `03-dominant7.yaml` | **1편 3~4장** (속7화음, 감7·반감7화음) | `V7` 전위(`7/65/43/42`), `viio7`, `viiø7` |
| `04-secondary-mod.yaml` | **1편 5·7·8장, 2편 1·9장** (부7·비화성음·부속·근친조 전조·동형진행) | 부7화음, 부속화음(`V/x`), 비화성음(`PT/NT/ANT/SUS`), 근친조 전조, 아르페지오 6/4 |
| `05-bach-chorale.yaml` | **2편 10장** (바흐 코랄 실습) | `04` 전체 + 바흐 코랄 내성 교차(`A-T`/`T-B`) 경고 완화 |
| `06-chromatic-advanced.yaml` | **1편 6장, 2편 2~8장** (속9·부감7·변성·나폴리6·증6·중속·증3·고급전조) | `V9`, `viio7/x`, `iv`/`bVI`/`bVII`, `bII6(N6)`, `It6`/`Fr43`/`Ger65`, `V+`, 24조 고급 전조 |
| `custom-template.yaml` | **사용자 직접 지정** | 복사해서 내 과제 진도에 맞게 자유롭게 수정 |

---

## 🚀 5분 빠른 시작 (설치)

### 1. 준비물
- **Python 3.10 이상**
- **MuseScore 4** (무료, 첨삭된 `.musicxml` 악보를 열어보고 재생할 때 권장)

### 2. 저장소 내려받기 및 패키지 설치
```bash
git clone https://github.com/<your-username>/harmony-practice-skill.git
cd harmony-practice-skill

# 가상환경 생성 및 활성화 (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# macOS / Linux라면:
# source .venv/bin/activate

# 의존성 설치 (music21, pyyaml)
pip install -r requirements.txt
```

---

## 💡 사용 방법 A: AI 에이전트 스킬로 쓰기 (추천)

Antigravity, Claude Code, Codex 등 `SKILL.md`를 지원하는 AI 에이전트에 이 폴더를 스킬로 등록하면, **자연어로 악보 파일만 넘겨도 검사·첨삭 악보 생성·양식 코칭·대안 악보 제작까지 한 번에** 해 줍니다.

### 실전 프롬프트 예시

1. **기본 소프라노 과제 첨삭 (단원 범위 + 시대 양식 지정)**
   > `my_homework.musicxml` 파일 점검해 줘.
   > 백병동 속7화음 단원(`03-dominant7`) 범위로 보고, **모차르트 고전파 스타일** 기준으로 피드백하고 빨간 펜 첨삭 악보도 만들어 줘.

2. **베이스 문제(주어진 베이스 / 숫자저음) 첨삭 & 소프라노 선율 코칭**
   > `bass_ex04.musicxml`은 **베이스 문제**야(베이스 고정).
   > 백병동 `02-triads-inversions` 범위로 점검해 주고, 오류가 없으면서 **소프라노 선율이 더 자연스럽게 흐르는 고전파 대안 악보**도 만들어 줘.

3. **오류 수정 + 양식별 대안 악보 요청**
   > 내 풀이에서 소프라노 선율은 그대로 두고, 오류가 0건이 되도록 **최소 수정안**과 **바흐 코랄풍 추천안** 두 가지 `.musicxml`로 만들어 줘.

4. **악보 파일 없이 텍스트로 빠르게 물어보기**
   > C장조 4/4박자야. `02-triads-inversions` 범위로 이 4성부 진행 검사해 줘:
   > `S: E5 F5 E5 D5 C5` / `A: C5 C5 C5 B4 C5` / `T: G4 F4 G4 G4 E4` / `B: C3 A3 G3 G2 C3`

---

## 🛠️ 사용 방법 B: 터미널(CLI)에서 직접 실행하기

AI 에이전트 없이도 Python 명령어로 바로 규칙 검사와 빨간 펜 첨삭 악보를 만들 수 있습니다.

### 1. 샘플로 먼저 동작 체험해 보기
```bash
python examples/generate_sample_xml.py
```
`examples/` 폴더에 원본 악보, 빨간 펜 첨삭 악보(`ex01_soprano_annotated.musicxml`), 고전파 수정안(`ex01_soprano_fixed.musicxml`)이 자동 생성됩니다.

### 2. 내 악보 파일 검사 & 첨삭 악보 만들기
```bash
# 1단계: 규칙 검사 실행 (JSON 리포트 생성)
python scripts/check_rules.py 내과제.musicxml \
  --profile profiles/03-dominant7.yaml \
  --style classical \
  --json-out 내과제_report.json

# 2단계: 빨간 펜 첨삭 악보 생성
python scripts/annotate_score.py 내과제.musicxml \
  --report 내과제_report.json \
  --out 내과제_annotated.musicxml
```

#### 주요 옵션
- `--profile`: 사용할 단원 프로파일 YAML 경로 (기본값: `profiles/03-dominant7.yaml`)
- `--style`: 채점 양식 선택
  - `textbook-strict` — 교과서 엄격 기준 (내성 이끔음 하행·반진행 8도 엄격 체크)
  - `classical` — 18~19세기 모차르트·베토벤 고전파 기준
  - `bach-chorale` — 바흐 코랄 기준
- `--key`: 조성을 직접 지정하고 싶을 때 (예: `--key C`, `--key a`, `--key Bb`, `--key f#`)

### 3. 간편 텍스트 표기 → MusicXML 악보로 변환하기
악보 프로그램 없이 메모장에 아래처럼 적어 `.txt`로 저장하면 4단 SATB `.musicxml`로 바꿀 수 있습니다.

```text
TITLE: 소프라노 실습 01
KEY: C
TIME: 4/4
S: E5:1 F5:1 G5:1 E5:1 | D5:1 C5:1 B4:1 C5:1
A: C5:1 C5:1 B4:1 C5:1 | A4:1 G4:1 F4:1 E4:1
T: G4:1 F4:1 D4:1 C4:1 | D4:1 E4:1 D4:1 C4:1
B: C3:1 A3:1 G3:1 A3:1 | F3:1 G3:1 G3:1 C3:1
```
*(음표 뒤 `:숫자`는 4분음표 기준 길이입니다. `1`=4분음표, `0.5`=8분음표, `2`=2분음표, `R`=쉼표)*

```bash
python scripts/build_score.py my_exercise.txt --out my_exercise.musicxml
```

---

## 🎹 MuseScore 악보 작성 & 첨삭 악보 읽는 법

### 악보 내보내기 팁 (MuseScore 4 기준)
- **가장 추천하는 형식:** `4단 합창 보표(SATB)`로 Soprano / Alto / Tenor / Bass를 각각 입력한 뒤 `파일 → 내보내기 → MusicXML (.musicxml / .mxl)` 저장.
- **피아노 대보표(2단)로 입력할 때:**
  - 오른손(높은음자리표): `성부 1(Voice 1) = Soprano`, `성부 2(Voice 2) = Alto`
  - 왼손(낮은음자리표): `성부 1(Voice 1) = Tenor`, `성부 2(Voice 2) = Bass`
  - *(주의: 오른손에 3음 + 왼손에 베이스 1음처럼 3+1 건반 배치로 묶어 입력하면 성부 추적이 모호해지므로 경고가 표시됩니다.)*

### 첨삭 악보(`*_annotated.musicxml`) 기호 보는 법
MuseScore에서 `*_annotated.musicxml`을 열면 다음과 같이 표시됩니다.

- **빨간 음표 (`!P5(S-B)`, `!H8(S-B)`, `!LT미해결` 등):** 치명적 규칙 위반 (`Error`)
- **주황 음표 (`?LT하행`, `?기능역행`, `?화성정체` 등):** 경고 또는 양식별 조건부 허용 (`Warning`)
- **성부 위 괄호 표기 (`(PT)`, `(NT)`, `(SUS)`, `(ANT)`):** 자동 인식된 비화성음 (경과음·보조음·계류음·선행음)
- **베이스 아래 기호 (`I`, `ii6`, `I64`, `V7/V`, `[→G major]`):** 로마숫자 화성 분석 및 전조 지점 (`[범위외]`가 붙으면 현재 프로파일에서 미허용된 화성)

---

## ⚙️ 내 과제에 맞게 프로파일 커스터마이징하기

`profiles/custom-template.yaml`을 복사해 원하는 단원 조건만 골라 켤 수 있습니다.

```yaml
name: "내 화성학 중간고사 범위"
id: "midterm"
default_style: "classical"       # textbook-strict | classical | bach-chorale

allowed_chords:
  major: ["I", "ii", "IV", "V", "vi", "V7"]
  minor: ["i", "iio", "iv", "V", "VI", "V7"]

allowed_inversions:
  triads: [0, 1, 2]              # 0=기본, 1=6화음, 2=6/4화음
  sevenths: [0, 1, 2, 3]         # 0=7, 1=65, 2=43, 3=42

allow_64_types: ["cadential", "passing", "pedal"]
non_chord_tones: false           # 비화성음 허용 여부
allow_secondary_dominants: false # 부속화음 허용 여부
allow_modulation: false          # 국소 전조 추적 여부
```

---

## ✅ 검증된 신뢰도 (백테스트 요약)

이 스킬의 검사 엔진은 다음 4개 테스트 스위트로 검증되었습니다.

| 테스트 스위트 | 규모 | 결과 |
| :--- | :--- | :--- |
| **합성 규칙 단위·정밀도·회귀 테스트** (`tests/run_backtest.py`) | 25개 케이스 | **25 / 25 PASS (100%)** |
| **백병동 『화성학』 전 단원 백테스트** (`tests/run_baek_curriculum_backtest.py`) | 1편 2장 ~ 2편 9장 (18개 단원) | **18 / 18 오류 0건** (전 단원 완전 지원) |
| **스포소빈 화성학 교과서 정답 (SHTE V1.0)** (`tests/run_shte_backtest.py`) | 193곡 · 4,523 슬라이스 | 파싱 100%, 자동 조성 감지 **99.0%**, Ch.4·Ch.14 **100%**, 병행 5·8도 오탐 **0.07% 이하** |
| **실제 J.S. 바흐 4성부 코랄 코퍼스** (`music21.corpus`) | 20곡 · 1,566 슬라이스 | 파싱 100%, 비화성음·전조 필터 적용 후 `OUT_OF_SCOPE` **-73.6%** 감소 |

---

## ❓ 자주 묻는 질문 (FAQ)

**Q. 왜 바흐 코랄이나 스포소빈 정답 악보에서도 가끔 경고(Warning)가 뜨나요?**
- 교과서 엄격 규칙(예: 내성 이끔음 `7→5` 하행, 내성 은복 5도, 감5도→완전5도)은 실제 바흐·모차르트 작품에서는 조건부로 허용되는 경우가 많습니다. 치명적 위반(`Error`)과 구분해 학습자가 의식적으로 판단할 수 있도록 `Warning`으로 안내합니다.

**Q. Windows 터미널에서 한글이 깨져 보입니다.**
- PowerShell에서 실행 전 `$env:PYTHONIOENCODING = "utf-8"`을 한 번 입력하고 실행하시면 깔끔하게 출력됩니다.

**Q. 직접 만든 테스트나 백테스트를 다시 돌려보고 싶습니다.**
```bash
python tests/run_backtest.py
python tests/run_baek_curriculum_backtest.py
```
