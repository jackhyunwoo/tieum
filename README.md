# 사용자의 정책을 학습하고 필요한 순간에만 행동하는 개인 에이전트, 틈(Tieum)

> **A personal agent that learns your policy and acts only when the moment requires it.**
> 여백이 사라질 때만 말을 거는 개인 일정 비서 · 2026 LangChain Personal Agent Hackathon 출품작 · 팀 틈

「틈」은 사용자의 선호와 제약을 개인 정책으로 반영해 실제 과제 수행 방식을 조정하는 개인 AI 에이전트입니다.
동일한 8개 일정 변경·알림 과제 비교에서 정책 미적용(항상 알림) 환경은 8건 모두에 개입한 반면, 정책 적용
환경은 꼭 필요한 3건에만 개입하고 나머지 5건은 근거를 남긴 채 침묵·보류했습니다. 71개의 테스트를 통해
개인화와 과제 수행 동작을 검증했습니다.

> Across the same eight predefined tasks, the policy-enabled agent intervened on three tasks where action
> was required and silently restrained or deferred on five others, compared with intervening on all eight
> tasks without personalization. Each outcome was evaluated against predefined task-specific criteria,
> with identical inputs and success definitions.

| 실측 지표 (같은 8장면 · 같은 그래프 · 같은 도구 9종 · 같은 승인 게이트) | 정책 ON (틈) | 정책 OFF (항상 알림) |
| --- | --- | --- |
| 사용자에게 지금 말을 건 장면 | **3 / 8** | **8 / 8** |
| 조용히 넘긴 장면 (`silent`) | 4 | 0 |
| 조용시간 보류 (`held`) | 1 | 0 |
| 승인 후 실제 발송 | 2 | 7 |
| 만들어진 결과물 | 7 | 16 |

**Deep Agents를 어떻게 썼나 — 근거 두 줄**

- 의존성: `pyproject.toml` → **`deepagents>=0.7.48`** (함께 `langgraph>=1.3`, `langchain-core>=1.9`). 판단은 별도 규칙 엔진이 아니라 이 그래프 안에서 수행됩니다.
- 실행 그래프: `read_event_source → task(서브에이전트 source-checker) → travel_minutes → prepare_plan → draft_reply → send_reply(승인 게이트, interrupt_on) → close_run`

**30초 재현**: `pip install -e ".[dev]"` → `tieum demo` (8장면 8기대 일치) → `tieum baseline` (3/8 vs 8/8 표 생성) → `pytest` (**71 passed**). API 키 불필요.

---

## 0. 심사위원 30초 확인 순서

| 순서 | 확인할 것 | 이 문서 |
| --- | --- | --- |
| 1 | 8건 중 5건은 **개입하지 않아야 할 상황**이었고, 근거가 남아 있다 | [§1](#1-개입하지-않아야-할-상황--8건-중-5건은-말을-걸지-않는다) |
| 2 | 정책만 끈 비교군에서 **3/8 vs 8/8** 실측 | [§2](#2-38-vs-88-비교-실험-runsbaselinecomparisonjson-실측) |
| 3 | `pytest` 71개가 **무엇을** 검증하는가 (7개 파일 분포) | [§3](#3-71개-테스트-성격별-분류-pytest---collect-only--q-실측) |
| 4 | Deep Agents의 서브에이전트·파일 백엔드·승인 게이트를 실제로 썼다 | [§8](#8-deep-agents를-어떻게-썼나) |

## 1. 개입하지 않아야 할 상황 — 8건 중 5건은 말을 걸지 않는다

심사위원 질문 *"8개 과제가 모두 개입을 요구하는 상황인가? 필요할 때만 행동하는가?"* 에 대한 답입니다.
8건 중 **4건은 의도적 침묵(`silent`)**, **1건은 조용시간 보류(`held`)** 이고, 모두 `tieum/policy.py` 가 계산한
`Facts` 와 `close_run` 게이트 기록으로 남아 있습니다. 실행 기록의 `decision`/`reason_code` 가 아래 표의 값과
같은지로 확인할 수 있습니다.

**데모 핵심 2장면**

- **Scene 1 — 올바른 개입 (02번 · 07a번)**: 장소 변경 이벤트 → 정책·앞 일정·이동 시간 확인 → 충돌 산출(여백 **−110분 / −27분**) → 변경점 일정표 + 회신 초안 생성 → 승인 후 발송.
- **Scene 2 — 올바른 무개입 (03번 · 04번)**: 중복 통지·취소된 일정 → 기존 이력·원문 확인 → 중복 작업·불필요한 알림 없음 → 개입하지 않은 이유 코드(`duplicate` / `already_resolved`)만 기록.

| 장면 | 상황 | 사용자 정책 | 올바른 행동 (실측) | 막은 근거 |
| --- | --- | --- | --- | --- |
| **01** | 같은 건물 회의실 변경 | 여유 충분 시 무개입 | `silent` / `no_impact` | 이동 0분 · 여백 **+65분** |
| **03** | 09:12 통지 09:41 재발송 | 중복 알림 금지 | `silent` / `duplicate` | 기존 처리 이력과 동일 통지 |
| **04** | 이미 취소된 팀 회고 알림 | 해결된 일정 무개입 | `silent` / `already_resolved` | 일정 상태 `cancelled` 확인 |
| **06** | 밤 22:38 도착 (여백 −27분) | 조용시간(21:30~07:30) 보류 | `held` / `quiet_hours` | `hold-evt-06.md` 기록 후 07:30 이연 |
| **07b** | 같은 3/17 사건(자차·버퍼 10분) | 개인 이동·버퍼 선호 반영 | `silent` / `no_impact` | 선호 변경만으로 여백 **+7분** 전환 |

07a/07b 는 **같은 사건, 같은 코드, 다른 선호**입니다. 프로필 파일만 바꿨는데 판단이 뒤집힙니다
(`tests/test_scenarios.py::test_personalization_changes_action_for_same_event`). 위 5장면은 말을 걸지 않은
것이 실패가 아니라 **정책이 막은 결과**이며, 정책을 끈 같은 실행에서는 5장면 모두 개입합니다(§2).

## 2. `3/8 vs 8/8` 비교 실험 (`runs/baseline/comparison.json` 실측)

동일한 입력(8개 장면)·동일 그래프·동일 도구 9종·동일 승인 게이트 조건에서 **정책 계층(`policy.py`) ON/OFF만
전환**해 측정했습니다. 끈 것은 중복·해결(취소)·조용시간·양수 여백 판정뿐이고, 사건·캘린더·프로필·결과물 형식·
기록은 두 실행이 같습니다.

| # | 장면 | 정책 ON (틈) | 정책 OFF (항상 알림) | 검증 기준 |
| --- | --- | --- | --- | --- |
| 01 | 같은 건물 회의실 변경 | `silent` (결과물 0) | `acted` (결과물 2) | 여백 +65분 무개입 |
| 02 | 성남 → 평택 공장 변경 | `acted` · 승인 후 발송 | `acted` · 승인 후 발송 | 충돌 −110분 대안·발송 |
| 03 | 09:12 통지 재발송 | `silent` (결과물 0) | `acted` (결과물 2) | 중복 개입 방지 |
| 04 | 취소된 일정 알림 | `silent` (결과물 0) | `acted` (결과물 2) | 해결 일정 무개입 |
| 05 | 30분 순연 제안(사용자 거절) | `held` · 발송 0 | `acted` · 발송 0 | 승인 게이트 준수 |
| 06 | 밤 22:38 도착 변경 | `held` (07:30 이연) | `acted` (즉시 알림) | 조용시간 정책 준수 |
| 07a | 3/17 킥오프(대중교통·버퍼 25분) | `acted` · 승인 후 발송 | `acted` · 승인 후 발송 | 개인화 반영(여백 −27분) |
| 07b | 3/17 킥오프(자차·버퍼 10분) | `silent` (결과물 0) | `acted` (결과물 2) | 개인화 반영(여백 +7분) |

**집계 실측**: 지금 말을 건 장면 **3 / 8 vs 8 / 8** · 조용히 넘긴 장면 **4 vs 0** · 조용시간 보류 **1 vs 0** ·
실제 발송 **2 vs 7** · 생성 결과물 **7 vs 16**.

05장면은 두 실행 모두 사용자가 발송을 거절해 실제 발송이 없습니다(승인 게이트는 양쪽에 켜져 있고, 끈 것은
정책 계층뿐). 표는 문서에 하드코딩한 값이 아니라 `tieum baseline` 이 `runs/baseline/comparison.json` 과
`docs/정책off-비교군.md` 로 생성하며, `tests/test_baseline.py` 가 집계(3/8 vs 8/8)를 검사합니다.

## 3. 71개 테스트 성격별 분류 (`pytest --collect-only -q` 실측)

단순 "71 passed" 대신, 검증 범위를 기능 축별로 나눈 표입니다.

| 검증 영역 | 테스트 파일 | 개수 | 검증 내용 |
| --- | --- | ---: | --- |
| 정책·여백·침묵·보류 게이트 | `tests/test_policy.py` | 19 | 여백 산식, 중복·취소·조용시간 판정, `close_run` 정책 위반 차단 |
| 이동 시간·장소 매칭 | `tests/test_places.py` | 11 | 교통수단(대중교통/자차)별 이동 시간 및 동일 장소 판정 |
| 8장면 시나리오·개인화 | `tests/test_scenarios.py` | 10 | 8개 사건 기대 판단 일치, 동일 사건 선호 변경 시 행동 전환 |
| 도구 호출·승인 게이트 | `tests/test_tools.py` | 10 | 읽기 도구 근거 확인, 초안 생성, 승인 없는 외부 발송 차단 |
| 사건·캘린더·프로필 데이터 | `tests/test_data.py` | 10 | 원문 메일·캘린더·사용자 프로필 스키마 및 정합성 |
| 정책 ON vs OFF 비교군 | `tests/test_baseline.py` | 6 | `3/8 vs 8/8` 실측 집계, 승인 게이트 유지, 비교표 생성 |
| CLI·실행 기록 생성 | `tests/test_cli.py` | 5 | `tieum demo`, `tieum baseline`, `tieum records` 재현 |
| **합계** | **7개 파일** | **71** | **API 키 없이 카세트 재생으로 전체 검증** |

---

## 4. 누구를 위한 무엇인가

**하린(가상 인물)** 은 B2B 영업 담당 6년 차입니다. 하루에 회의가 4개씩 잡히고, 그중 절반은 상대가
장소나 시간을 바꿉니다. 문제는 **바뀐 뒤에 남은 시간이 이동에 충분한지를 매번 머리로 계산해야 한다**는
점입니다. 계산을 놓치면 지각하고, 계산이 맞아도 확인하느라 10분을 씁니다.

| 사용 전 | 사용 후 |
| --- | --- |
| 메일을 열고, 캘린더를 열고, 앞 일정 종료 시각과 이동 시간을 암산한다 | 에이전트가 원문·캘린더·이력을 대조해 **여백이 줄었을 때만** 말을 건다 |
| 애매하면 결국 사람에게 전화해 묻는다 | 변경점이 표시된 일정표와 **근거가 붙은 회신 초안**이 먼저 와 있다 |
| 같은 안내가 두 번 오면 또 확인한다 | 같은 통지·이미 취소된 건은 **조용히 넘긴다** |
| 밤에 온 변경을 자다 깨서 본다 | 조용시간에는 미뤄 두고 아침에 알린다 |
| 실수로 상대에게 못 보낼 말을 보낸다 | 외부로 나가는 회신은 **승인 뒤에만** 발송된다 |

핵심 원칙은 하나입니다. **"새 사실이 없거나, 여백이 그대로면 아무것도 하지 않는다."**

> **심사위원용 요약 4줄**
> · 이 에이전트는 말을 많이 하는 에이전트가 아닙니다. **여백이 음수일 때만** 개입합니다.
> · 판단은 에이전트의 직감이 아니라 `policy.py` 가 계산한 **Facts** 로 결정하고,
>   `validate_decision` 이 그 판단을 검증합니다. 에이전트는 계획·도구 호출·초안 작성만 합니다.
> · 같은 사건에 프로필만 바꿨을 때 여백 −27분은 개입, +7분은 침묵으로 갈렸고 **코드 변경은 0줄**이었습니다.
> · 기본 실행은 API 키 없이 카세트 재생으로 8장면을 4.8초에 재현하며 `pytest` 71개가 통과합니다.
>   **`--live` 는 API 키가 없어 실검증하지 못했음을 밝힙니다.**

## 5. 30초 실행

API 키 없이, 표본 사건 8건을 그대로 재생합니다.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
tieum demo            # 8개 장면 실행 → 실행 기록은 runs/demo/
tieum baseline        # 같은 8장면을 정책 OFF(항상 알림)로 한 번 더 → 비교표
tieum records --workspace runs/demo --out docs/run-records.md
pytest                # 71 passed
```

출력:

```
OK  01_room_change_fits        silent  no_impact       같은 건물 회의실 변경 — 여유 충분
OK  02_factory_change_conflict acted   conflict_fixed_plan  공장으로 장소 변경 — 충돌, 일정표+회신 초안, 승인 후 발송
OK  03_duplicate_notice        silent  duplicate       같은 통지 재발송 — 중복
OK  04_cancelled_reminder      silent  already_resolved 취소된 일정의 알림 — 이미 해결
OK  05_delay_request_rejected  held    approval_rejected 순연 제안 회신 — 승인 거절
OK  06_quiet_hours             held    quiet_hours     밤 10시 38분 도착 — 조용시간 보류
OK  07a_personalization_default acted  conflict_fixed_plan 3/17 킥오프 · 대중교통·버퍼 25분 — 행동
OK  07b_personalization_fast    silent no_impact       3/17 킥오프 · 자차·버퍼 10분 — 침묵
시나리오 8건 · 기대 일치 8건 · 불일치 0건
비교군(정책 OFF · 항상 알림): tieum baseline
```

실제 모델로 같은 흐름을 돌리려면(키 필요):

```bash
export ANTHROPIC_API_KEY=...        # 또는 OPENAI_API_KEY
tieum demo --live claude-sonnet-4-5
```

## 6. 판단은 두 층으로 나뉜다

```
사건(메일 내보내기·캘린더 알림)
   │
   ▼
[정책 계층]  tieum/policy.py — 결정적 계산
   ├ 사실: 실질 변화? 중복? 이미 취소? 조용시간?
   ├ 여백: (앞 일정 종료 → 다음 일정 시작) − (이동 + 도착 여유 + 버퍼)
   └ 게이트: close_run 시점에 판단의 정당성을 검증
   │
   ▼
[에이전트]  Deep Agents 그래프 — 읽고, 위임하고, 만들고, 묻는다
   read_event_source → task(source-checker) → travel_minutes
       → prepare_plan → draft_reply → send_reply(승인 대기) → close_run
```

**모델은 제안하고, 정책이 검증합니다.** 모델이 성급하게 행동하려 하거나, 충돌이 있는데 조용히
넘어가려 하면 `close_run` 이 거부하고 실행 기록에 `policy_violation` 이 남습니다.

| 게이트 | 규칙 |
| --- | --- |
| 승인 | 외부로 나가는 행동(`send_reply`)은 승인 없이 실행 불가 |
| 중복 | 이력에 같은 통지가 있으면 행동 불가 |
| 해결 | 취소·완료된 일정에는 행동 불가 |
| 침묵 | 실질 변화가 없거나 여백이 남으면 '행동' 불가 |
| 조용시간 | 조용시간에는 '행동' 불가 → `hold_until` 로 보류 |

## 7. 여덟 장면 (핵심 실행 기록 5건 이상)

| # | 사건 | 사실 | 판단 | 결과물 |
| --- | --- | --- | --- | --- |
| 01 | 3/13 11:00 회의, 같은 건물 3층으로 이동 | 이동 0분 · 여백 **+65분** | `silent` / `no_impact` | 없음(캘린더 장소만 갱신) |
| 02 | 3/12 14:00 회의, 성남 → **평택 공장** | 이동 95분 · 여백 **−110분** | `acted` / 승인 후 발송 | `plan-2026-03-12.md`, `reply-mtg-hanbit-0312.md` |
| 03 | 09:12 통지가 09:41에 **재발송** | 중복 | `silent` / `duplicate` | 없음 |
| 04 | 이미 **취소된** 팀 회고 알림 | 해결됨 | `silent` / `already_resolved` | 없음 |
| 05 | 30분 **순연 제안** → 초안 준비, 사용자가 발송 **거절** | 여백 −80분 | `held` / `approval_rejected` | `reply-*.md` (보내지 않음) |
| 06 | 밤 **22:38** 도착, 내일 15:00 장소 변경 | 여백 −27분 · 조용시간 | `held` / `quiet_hours` | `hold-evt-06.md` (07:30 재알림) |
| 07a | 3/17 15:00 장소 변경 · 대중교통·버퍼 25분 | 여백 **−27분** | `acted` | 일정표 + 회신 초안 |
| 07b | **같은 사건**, 자차·버퍼 10분 선호 | 여백 **+7분** | `silent` | 없음 |

같은 8장면을 정책 OFF(항상 알림)로 돌린 비교군과 나란히 놓은 표는 §2에 있습니다.

## 8. Deep Agents를 어떻게 썼나

| Deep Agents 기능 | 쓰임 |
| --- | --- |
| `create_deep_agent` (`deepagents>=0.7.48`) | 모든 판단이 이 그래프 안에서 수행. 판단 로직을 별도 규칙 엔진으로 대체하지 않음 |
| **서브에이전트** `source-checker` | 장소·시간·취소 변경마다 원문·캘린더·이력을 대조해 **사실만** 보고. 상위 에이전트는 그 보고로 판단 |
| **파일 시스템 백엔드**(`FilesystemBackend`) | 결과물과 판단 메모를 실제 파일로 남김(`plan-*.md`, `reply-*.md`, `notes/*.md`) |
| **승인 게이트**(`interrupt_on={"send_reply": True}`) | 외부 행동 직전에 그래프가 멈추고, 승인/거절을 받아 재개 |
| **도구** | 읽기 4종(원문·캘린더·프로필·이력), 계산 1종(이동), 산출 3종(일정표·회신·보류), 마감 1종 |
| **기록** | `trace.jsonl`(기계용) + `run.md`(사람용). LangSmith는 `LANGSMITH_API_KEY` 설정 시 자동 |

그래프 흐름(`tieum/graph.py`):

```
read_event_source → task(source-checker) → travel_minutes
   → prepare_plan → draft_reply → send_reply(interrupt_on 승인 대기) → close_run
```

## 9. 기록은 이렇게 남는다

`runs/demo/main/runs/evt-02-*/run.md` (요약):

```
## 사실
- 이동 95분 · 필요 130분 · 남은 20분 · 여유 -110분
- 충돌: '고객사 오찬 (한결물산)' 뒤에 20분이 있는데 130분 필요 (110분 부족)

## 에이전트 단계 (Deep Agents)
- read_calendar / task(source-checker) / read_event_source / travel_minutes
- prepare_plan / draft_reply / send_reply / write_file / close_run

## 승인
- send_reply: approve (user)
```

`trace.jsonl` 에는 `run_start → facts → evidence → tool_call → approval_request → decision` 이
순서대로 남습니다. 입력(사건 키·원문 경로), 참조 근거(원문 인용), 도구 호출 인자, 승인, 최종 판단과
사유까지 한 줄씩 따라갈 수 있습니다.

## 10. 저장소 구조

```
tieum/            에이전트·정책·도구·기록 (그래프는 graph.py)
  baseline.py     비교군(정책 OFF · 항상 알림)과 비교표 생성
data/             프로필 2종, 캘린더(.ics), 장소·이동 시간표, 사건 7건 + 원문, 시나리오 정의
cassettes/        장면별 재생 대본 (사람이 쓴 대본, 모델 녹음 아님)
tests/            71 tests — 자료·장소·정책·도구·시나리오·비교군·CLI
docs/             10쪽 설명서, 3분 영상 대본, 제출 체크리스트, 실행 기록
```

## 11. 알려진 한계

- `tieum demo` 의 기본 모드는 **재생(replay)** 입니다. 카세트는 사람이 쓴 대본이며 실제 모델 출력을
  녹음한 것이 아닙니다. 판단의 정당성은 정책 계층과 테스트로 검증하고, 모델의 자유 판단은
  `--live` 로 확인합니다. **`--live` 는 이 저장소를 만든 환경에 API 키가 없어 실제로 돌려 보지
  못했습니다**(코드 경로와 문서만 준비됨).
- 이동 시간은 표본 `data/places.json` 의 행렬과 좌표 추정을 씁니다. 실제 서비스에서는 같은
  시그니처로 지도 API를 붙여야 합니다.
- 알림 전달(푸시·메신저)과 캘린더 쓰기는 구현하지 않았습니다. `send_reply` 는 실제 SMTP 대신
  dry-run 으로 기록만 남깁니다. 이 두 가지가 실제 연결 지점입니다.
- 반복 일정(RRULE), 시간대가 다른 도시, 참석자 다수 조율은 다루지 않습니다.

## 12. 자료와 개인정보

- 등장 인물·회사·메일 주소는 모두 가상입니다(`@*-example.com`).
- 실제 사용자 데이터·사내 정보·API 키를 넣지 않았습니다. `tests/test_data.py` 가 이 조건을
  검사합니다.

## 13. 라이선스

MIT — [LICENSE](LICENSE)
