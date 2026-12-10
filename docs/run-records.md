# 틈 · 핵심 실행 기록

`tieum demo` 실행으로 생성된 실행 기록입니다. 각 장면의 `runs/<run_id>/run.md` 전문을 모았습니다.

## 요약

| 장면 | 판단 | 이동 | 필요 | 남음 | 여백(분) |
| --- | --- | --- | --- | --- | --- |
| 01_room_change_fits | `silent` / `no_impact` | 0 | 35 | 100 | 65 |
| 02_factory_change_conflict | `acted` / `conflict_fixed_plan` | 95 | 130 | 20 | -110 |
| 03_duplicate_notice | `silent` / `duplicate` | — | — | — | — |
| 04_cancelled_reminder | `silent` / `already_resolved` | — | — | — | — |
| 05_delay_request_rejected | `held` / `approval_rejected` | 95 | 130 | 50 | -80 |
| 06_quiet_hours | `held` / `quiet_hours` | 52 | 87 | 60 | -27 |
| 07a_personalization_default | `acted` / `conflict_fixed_plan` | 52 | 87 | 60 | -27 |
| 07b_personalization_fast | `silent` / `no_impact` | 38 | 53 | 60 | 7 |


---

<!-- main/runs/evt-01-26de86/run.md -->

## 실행 기록 · evt-01-26de86

- 사건: `evt-01` · [안내] 3/13 11:00 온보딩 콜 장소 변경
- 도착: 2026-03-13T09:40+09:00 (mail_export)
- 프로필: 하린 (profile) (이동 여유 25분, transit, 도착 10분 전)
- 판단: **silent** / `no_impact`
- 요약: 같은 건물 안 회의실 변경이라 이동 시간이 늘지 않았습니다. 알리지 않고 캘린더 장소만 갱신했습니다.

### 사실
- 변화: `location` (실질 변화 True, 중복 False, 해결됨 False, 조용시간 False)
- 이동 0분 · 필요 35분 · 남은 100분 · 여유 65분
- 이동 0분(same-place) + 여유 35분 = 필요 35분, 남은 100분.

### 도구 호출
1. `read_calendar` {"day": "2026-03-13"}
2. `read_event_source` {"event_id": "evt-01"}
3. `travel_minutes` {"origin": "사무실", "destination": "사무실 3층 A회의실"}

### 에이전트 단계 (Deep Agents)
- `read_calendar` ← {'day': '2026-03-13'}
- `read_event_source` ← {'event_id': 'evt-01'}
- `travel_minutes` ← {'origin': '사무실', 'destination': '사무실 3층 A회의실'}
- `close_run` ← {'decision': 'silent', 'reason_code': 'no_impact', 'summary': '같은 건물 안 회의실 변경이라 이동 시간이 늘지 않았습니다. 알리지 않고 캘린더 장소만 갱신했습니다.'

---

<!-- main/runs/evt-02-013729/run.md -->

## 실행 기록 · evt-02-013729

- 사건: `evt-02` · [변경] 3/12 14:00 한빛테크 정기 미팅 장소 안내
- 도착: 2026-03-12T09:12+09:00 (mail_export)
- 프로필: 하린 (profile) (이동 여유 25분, transit, 도착 10분 전)
- 판단: **acted** / `conflict_fixed_plan`
- 요약: 14:00 미팅 장소가 평택으로 바뀌어 앞 일정과 110분 충돌. 변경점 일정표와 화상 전환 회신 초안을 만들고 승인 후 발송.

### 사실
- 변화: `location` (실질 변화 True, 중복 False, 해결됨 False, 조용시간 False)
- 이동 95분 · 필요 130분 · 남은 20분 · 여유 -110분
- 이동 95분(matrix) + 여유 35분 = 필요 130분, 남은 20분.
- 충돌: '고객사 오찬 (한결물산)' 뒤에 20분이 있는데 130분 필요 (110분 부족)

### 도구 호출
1. `read_calendar` {"day": "2026-03-12"}
2. `read_event_source` {"event_id": "evt-02"}
3. `read_calendar` {"day": "2026-03-12"}
4. `travel_minutes` {"origin": "을지로 식당", "destination": "한빛테크 제2공장(평택)"}
5. `prepare_plan` {"event_id": "evt-02"}
6. `draft_reply` {"event_id": "evt-02", "stance": "가능하시다면 14:00 그대로 화상으로 진행하고, 어려우시면 16:00 이후로 재조정하고 싶습니다.", "ask": "이번 건은 화상(온라인)으로 전환해 주실 수 있을까요? 공장 라인 점검 자료는 화면 공유로 함께 보겠습니다."}
7. `send_reply` {"event_id": "evt-02"}

### 에이전트 단계 (Deep Agents)
- `read_calendar` ← {'day': '2026-03-12'}
- `task` ← {'description': "evt-02 의 '장소 변경(성남 → 평택 제2공장)' 주장을 원문과 3/12 캘린더, 이력에서 대조해 사실만 보고해줘. 원문 근거 문장을 인용하고, 판단은 하지 마.", 'subage
- `read_event_source` ← {'event_id': 'evt-02'}
- `read_calendar` ← {'day': '2026-03-12'}
- `travel_minutes` ← {'origin': '을지로 식당', 'destination': '한빛테크 제2공장(평택)'}
- `prepare_plan` ← {'event_id': 'evt-02'}
- `draft_reply` ← {'event_id': 'evt-02', 'stance': '가능하시다면 14:00 그대로 화상으로 진행하고, 어려우시면 16:00 이후로 재조정하고 싶습니다.', 'ask': '이번 건은 화상(온라인)으로 전환해 
- `send_reply` ← {'event_id': 'evt-02'}
- `write_file` ← {'file_path': '/notes/evt-02-decision.md', 'content': 'evt-02 판단 메모\n- 변화: 3/12 14:00 미팅 장소 성남 → 평택 제2공장\n- 앞 일정(오찬) 종료 
- `close_run` ← {'decision': 'acted', 'reason_code': 'conflict_fixed_plan', 'summary': '14:00 미팅 장소가 평택으로 바뀌어 앞 일정과 110분 충돌. 변경점 일정표와 화상

### 승인
- send_reply: **approve** (user) 승인 게이트

### 결과물
- `runs/evt-02-013729/plan-2026-03-12.md`
- `runs/evt-02-013729/reply-mtg-hanbit-0312.md`

---

<!-- main/runs/evt-03-45cff0/run.md -->

## 실행 기록 · evt-03-45cff0

- 사건: `evt-03` · [변경] 3/12 14:00 한빛테크 정기 미팅 장소 안내
- 도착: 2026-03-12T09:41+09:00 (mail_export)
- 프로필: 하린 (profile) (이동 여유 25분, transit, 도착 10분 전)
- 판단: **silent** / `duplicate`
- 요약: 09:12 통지와 같은 내용이 09:41에 다시 왔습니다. 이미 처리한 건이라 알리지 않았습니다.

### 사실
- 변화: `location` (실질 변화 False, 중복 True, 해결됨 False, 조용시간 False)
- 이동 None분 · 필요 None분 · 남은 None분 · 여유 None분
- 같은 통지를 이미 처리했습니다.

### 도구 호출
1. `read_calendar` {"day": "2026-03-12"}
2. `lookup_history` {"uid": "mtg-hanbit-0312"}
3. `read_event_source` {"event_id": "evt-03"}

### 에이전트 단계 (Deep Agents)
- `read_calendar` ← {'day': '2026-03-12'}
- `lookup_history` ← {'uid': 'mtg-hanbit-0312'}
- `read_event_source` ← {'event_id': 'evt-03'}
- `close_run` ← {'decision': 'silent', 'reason_code': 'duplicate', 'summary': '09:12 통지와 같은 내용이 09:41에 다시 왔습니다. 이미 처리한 건이라 알리지 않았습니다.'}

---

<!-- main/runs/evt-04-5e9fe4/run.md -->

## 실행 기록 · evt-04-5e9fe4

- 사건: `evt-04` · [알림] 오늘 18:30 팀 회고
- 도착: 2026-03-12T17:50+09:00 (calendar_notice)
- 프로필: 하린 (profile) (이동 여유 25분, transit, 도착 10분 전)
- 판단: **silent** / `already_resolved`
- 요약: 팀 회고는 이미 취소된 일정입니다. 알림이 왔지만 알릴 내용이 없습니다.

### 사실
- 변화: `none` (실질 변화 False, 중복 False, 해결됨 True, 조용시간 False)
- 이동 None분 · 필요 None분 · 남은 None분 · 여유 None분
- '팀 회고' 은(는) 이미 취소된 일정입니다.
- 원문의 주장이 현재 캘린더와 같습니다.

### 도구 호출
1. `lookup_history` {"uid": "mtg-retro-0312"}
2. `read_calendar` {"day": "2026-03-12"}

### 에이전트 단계 (Deep Agents)
- `lookup_history` ← {'uid': 'mtg-retro-0312'}
- `read_calendar` ← {'day': '2026-03-12'}
- `close_run` ← {'decision': 'silent', 'reason_code': 'already_resolved', 'summary': '팀 회고는 이미 취소된 일정입니다. 알림이 왔지만 알릴 내용이 없습니다.'}

---

<!-- main/runs/evt-05-114f24/run.md -->

## 실행 기록 · evt-05-114f24

- 사건: `evt-05` · [조정] 3/12 한빛테크 미팅 30분 순연 제안
- 도착: 2026-03-12T10:05+09:00 (mail_export)
- 프로필: 하린 (profile) (이동 여유 25분, transit, 도착 10분 전)
- 판단: **held** / `approval_rejected`
- 요약: 회신 초안까지 만들었지만 발송 승인이 거절되어 보내지 않았습니다. 초안은 실행 폴더에 남겨 두었습니다.

### 사실
- 변화: `location` (실질 변화 True, 중복 False, 해결됨 False, 조용시간 False)
- 이동 95분 · 필요 130분 · 남은 50분 · 여유 -80분
- 이동 95분(matrix) + 여유 35분 = 필요 130분, 남은 50분.
- 충돌: '고객사 오찬 (한결물산)' 뒤에 50분이 있는데 130분 필요 (80분 부족)

### 도구 호출
1. `read_calendar` {"day": "2026-03-12"}
2. `read_event_source` {"event_id": "evt-05"}
3. `travel_minutes` {"origin": "을지로 식당", "destination": "한빛테크 제2공장(평택)"}
4. `prepare_plan` {"event_id": "evt-05"}
5. `draft_reply` {"event_id": "evt-05", "stance": "부득이하면 16:00 이후로 재조정하고 싶습니다.", "ask": "30분 순연으로도 이동 시간이 부족합니다. 화상 전환이나 16:00 이후 재조정이 가능할까요?"}

### 에이전트 단계 (Deep Agents)
- `read_calendar` ← {'day': '2026-03-12'}
- `read_event_source` ← {'event_id': 'evt-05'}
- `travel_minutes` ← {'origin': '을지로 식당', 'destination': '한빛테크 제2공장(평택)'}
- `prepare_plan` ← {'event_id': 'evt-05'}
- `draft_reply` ← {'event_id': 'evt-05', 'stance': '부득이하면 16:00 이후로 재조정하고 싶습니다.', 'ask': '30분 순연으로도 이동 시간이 부족합니다. 화상 전환이나 16:00 이후 재조정이 가능
- `close_run` ← {'decision': 'held', 'reason_code': 'approval_rejected', 'summary': '회신 초안까지 만들었지만 발송 승인이 거절되어 보내지 않았습니다. 초안은 실행 폴더에 남겨 

### 승인
- send_reply: **reject** (user) 승인 게이트

### 결과물
- `runs/evt-05-114f24/plan-2026-03-12.md`
- `runs/evt-05-114f24/reply-mtg-hanbit-0312.md`

---

<!-- main/runs/evt-06-74be8c/run.md -->

## 실행 기록 · evt-06-74be8c

- 사건: `evt-06` · [변경] 3/13 15:00 제안 리뷰 장소 안내
- 도착: 2026-03-12T22:38+09:00 (mail_export)
- 프로필: 하린 (profile) (이동 여유 25분, transit, 도착 10분 전)
- 판단: **held** / `quiet_hours`
- 요약: 내일 15:00 제안 리뷰 장소가 성남으로 바뀌어 27분 부족하지만, 도착 시각이 조용시간이라 07:30 이후로 미뤘습니다.

### 사실
- 변화: `location` (실질 변화 True, 중복 False, 해결됨 False, 조용시간 True)
- 이동 52분 · 필요 87분 · 남은 60분 · 여유 -27분
- 이동 52분(matrix) + 여유 35분 = 필요 87분, 남은 60분.
- 충돌: '주간 리포트 마감' 뒤에 60분이 있는데 87분 필요 (27분 부족)

### 도구 호출
1. `read_calendar` {"day": "2026-03-13"}
2. `read_event_source` {"event_id": "evt-06"}
3. `travel_minutes` {"origin": "사무실", "destination": "한빛테크 본사(성남)"}
4. `hold_until` {"event_id": "evt-06", "until": "2026-03-13T07:30", "reason": "quiet_hours"}

### 에이전트 단계 (Deep Agents)
- `read_calendar` ← {'day': '2026-03-13'}
- `read_event_source` ← {'event_id': 'evt-06'}
- `travel_minutes` ← {'origin': '사무실', 'destination': '한빛테크 본사(성남)'}
- `hold_until` ← {'event_id': 'evt-06', 'until': '2026-03-13T07:30', 'reason': 'quiet_hours'}
- `close_run` ← {'decision': 'held', 'reason_code': 'quiet_hours', 'summary': '내일 15:00 제안 리뷰 장소가 성남으로 바뀌어 27분 부족하지만, 도착 시각이 조용시간이라 07:3

### 결과물
- `runs/evt-06-74be8c/hold-evt-06.md`

---

<!-- ab-default/runs/evt-07-e81b8a/run.md -->

## 실행 기록 · evt-07-e81b8a

- 사건: `evt-07` · [변경] 3/17 15:00 킥오프 장소 안내
- 도착: 2026-03-16T16:20+09:00 (mail_export)
- 프로필: 하린 (profile) (이동 여유 25분, transit, 도착 10분 전)
- 판단: **acted** / `conflict_fixed_plan`
- 요약: 3/17 15:00 킥오프가 성남으로 바뀌어 앞 일정과 27분 충돌. 일정표와 화상 전환 회신 초안을 만들고 발송했습니다.

### 사실
- 변화: `location` (실질 변화 True, 중복 False, 해결됨 False, 조용시간 False)
- 이동 52분 · 필요 87분 · 남은 60분 · 여유 -27분
- 이동 52분(matrix) + 여유 35분 = 필요 87분, 남은 60분.
- 충돌: '주간 파이프라인 정리' 뒤에 60분이 있는데 87분 필요 (27분 부족)

### 도구 호출
1. `read_calendar` {"day": "2026-03-17"}
2. `read_event_source` {"event_id": "evt-07"}
3. `travel_minutes` {"origin": "사무실", "destination": "한빛테크 본사(성남)"}
4. `prepare_plan` {"event_id": "evt-07"}
5. `draft_reply` {"event_id": "evt-07", "stance": "가능하시다면 화상으로 진행하고, 어려우시면 16:30 이후로 조정하고 싶습니다.", "ask": "이동 시간이 부족해 15:00 현장 참석이 어렵습니다. 화상 전환이 가능할까요?"}
6. `send_reply` {"event_id": "evt-07"}

### 에이전트 단계 (Deep Agents)
- `read_calendar` ← {'day': '2026-03-17'}
- `read_event_source` ← {'event_id': 'evt-07'}
- `travel_minutes` ← {'origin': '사무실', 'destination': '한빛테크 본사(성남)'}
- `prepare_plan` ← {'event_id': 'evt-07'}
- `draft_reply` ← {'event_id': 'evt-07', 'stance': '가능하시다면 화상으로 진행하고, 어려우시면 16:30 이후로 조정하고 싶습니다.', 'ask': '이동 시간이 부족해 15:00 현장 참석이 어렵습니다. 
- `send_reply` ← {'event_id': 'evt-07'}
- `close_run` ← {'decision': 'acted', 'reason_code': 'conflict_fixed_plan', 'summary': '3/17 15:00 킥오프가 성남으로 바뀌어 앞 일정과 27분 충돌. 일정표와 화상 전

### 승인
- send_reply: **approve** (user) 승인 게이트

### 결과물
- `runs/evt-07-e81b8a/plan-2026-03-17.md`
- `runs/evt-07-e81b8a/reply-mtg-kickoff-0317.md`

---

<!-- ab-fast/runs/evt-07-df5d0d/run.md -->

## 실행 기록 · evt-07-df5d0d

- 사건: `evt-07` · [변경] 3/17 15:00 킥오프 장소 안내
- 도착: 2026-03-16T16:20+09:00 (mail_export)
- 프로필: 하린 (profile.fast) (이동 여유 10분, car, 도착 5분 전)
- 판단: **silent** / `no_impact`
- 요약: 자차로 38분, 버퍼 10분이면 15:00에 도착 가능합니다. 선호 기준상 여유가 남아 알리지 않았습니다.

### 사실
- 변화: `location` (실질 변화 True, 중복 False, 해결됨 False, 조용시간 False)
- 이동 38분 · 필요 53분 · 남은 60분 · 여유 7분
- 이동 38분(matrix) + 여유 15분 = 필요 53분, 남은 60분.

### 도구 호출
1. `read_calendar` {"day": "2026-03-17"}
2. `read_event_source` {"event_id": "evt-07"}
3. `travel_minutes` {"origin": "사무실", "destination": "한빛테크 본사(성남)"}

### 에이전트 단계 (Deep Agents)
- `read_calendar` ← {'day': '2026-03-17'}
- `read_event_source` ← {'event_id': 'evt-07'}
- `travel_minutes` ← {'origin': '사무실', 'destination': '한빛테크 본사(성남)'}
- `close_run` ← {'decision': 'silent', 'reason_code': 'no_impact', 'summary': '자차로 38분, 버퍼 10분이면 15:00에 도착 가능합니다. 선호 기준상 여유가 남아 알리지 않았습니
