# 틈 (Tieum)

> **여백이 사라질 때만 말을 거는 개인 일정 비서.**
> A personal schedule guardian that stays quiet until your margin disappears.

2026 LangChain Personal Agent Hackathon 출품작 · 팀 틈 · LangChain **Deep Agents** 기반

---

## 1. 누구를 위한 무엇인가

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

## 2. 30초 실행

API 키 없이, 표본 사건 8건을 그대로 재생합니다.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
tieum demo            # 8개 장면 실행 → 실행 기록은 runs/demo/
pytest                # 65 passed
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
```

실제 모델로 같은 흐름을 돌리려면(키 필요):

```bash
export ANTHROPIC_API_KEY=...        # 또는 OPENAI_API_KEY
tieum demo --live claude-sonnet-4-5
```

## 3. 판단은 두 층으로 나뉜다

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

## 4. 여덟 장면 (핵심 실행 기록 5건 이상)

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

07a/07b 는 **같은 사건, 같은 코드, 다른 선호**입니다. 선호만 바꿨는데 판단이 뒤집힙니다
(`tests/test_scenarios.py::test_personalization_changes_action_for_same_event`).

## 5. Deep Agents를 어떻게 썼나

| Deep Agents 기능 | 쓰임 |
| --- | --- |
| `create_deep_agent` | 모든 판단이 이 그래프 안에서 수행. 판단 로직을 별도 규칙 엔진으로 대체하지 않음 |
| **서브에이전트** `source-checker` | 장소·시간·취소 변경마다 원문·캘린더·이력을 대조해 **사실만** 보고. 상위 에이전트는 그 보고로 판단 |
| **파일 시스템 백엔드**(`FilesystemBackend`) | 결과물과 판단 메모를 실제 파일로 남김(`plan-*.md`, `reply-*.md`, `notes/*.md`) |
| **승인 게이트**(`interrupt_on={"send_reply": True}`) | 외부 행동 직전에 그래프가 멈추고, 승인/거절을 받아 재개 |
| **도구** | 읽기 4종(원문·캘린더·프로필·이력), 계산 1종(이동), 산출 3종(일정표·회신·보류), 마감 1종 |
| **기록** | `trace.jsonl`(기계용) + `run.md`(사람용). LangSmith는 `LANGSMITH_API_KEY` 설정 시 자동 |

## 6. 기록은 이렇게 남는다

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

## 7. 저장소 구조

```
tieum/            에이전트·정책·도구·기록 (그래프는 graph.py)
data/             프로필 2종, 캘린더(.ics), 장소·이동 시간표, 사건 7건 + 원문, 시나리오 정의
cassettes/        장면별 재생 대본 (사람이 쓴 대본, 모델 녹음 아님)
tests/            65 tests — 자료·장소·정책·도구·시나리오·CLI
docs/             10쪽 설명서, 3분 영상 대본, 제출 체크리스트, 실행 기록
```

## 8. 알려진 한계

- `tieum demo` 의 기본 모드는 **재생(replay)** 입니다. 카세트는 사람이 쓴 대본이며 실제 모델 출력을
  녹음한 것이 아닙니다. 판단의 정당성은 정책 계층과 테스트로 검증하고, 모델의 자유 판단은
  `--live` 로 확인합니다. **`--live` 는 이 저장소를 만든 환경에 API 키가 없어 실제로 돌려 보지
  못했습니다**(코드 경로와 문서만 준비됨).
- 이동 시간은 표본 `data/places.json` 의 행렬과 좌표 추정을 씁니다. 실제 서비스에서는 같은
  시그니처로 지도 API를 붙여야 합니다.
- 알림 전달(푸시·메신저)과 캘린더 쓰기는 구현하지 않았습니다. `send_reply` 는 실제 SMTP 대신
  dry-run 으로 기록만 남깁니다. 이 두 가지가 실제 연결 지점입니다.
- 반복 일정(RRULE), 시간대가 다른 도시, 참석자 다수 조율은 다루지 않습니다.

## 9. 자료와 개인정보

- 등장 인물·회사·메일 주소는 모두 가상입니다(`@*-example.com`).
- 실제 사용자 데이터·사내 정보·API 키를 넣지 않았습니다. `tests/test_data.py` 가 이 조건을
  검사합니다.

## 10. 라이선스

MIT — [LICENSE](LICENSE)
