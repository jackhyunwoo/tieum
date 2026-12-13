#!/usr/bin/env python3
"""제출 ZIP 빌더 — 고정 커밋(tag submission)에서 소스를 뜯어 한 묶음으로 만든다.

    python docs/build_submission_zip.py

만드는 것 (work/tieum-submission-<sha>.zip):
  00-tieum-submission-all.pdf   표지 + 설명서 + 실행 기록
  01-manual-10pages.pdf         10쪽 설명서
  02-run-records-8.pdf          핵심 실행 기록 8건 전문
  03-submission-guide.md        제출 안내(커밋 해시·재현 명령·심사 기준 대응)
  04-source-tieum-<sha>.zip     tag submission 의 전체 소스
  05-video-script-3min.md       3분 영상 대본
"""

from __future__ import annotations

import io
import shutil
import subprocess
import zipfile
from pathlib import Path

from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT.parent
FONT_DIR = Path("/workspace/work/fonts")
if not (FONT_DIR / "NanumGothic-Regular.ttf").exists():
    FONT_DIR = ROOT / "docs" / "fonts"

pdfmetrics.registerFont(TTFont("Nanum", str(FONT_DIR / "NanumGothic-Regular.ttf")))
pdfmetrics.registerFont(TTFont("NanumBold", str(FONT_DIR / "NanumGothic-Bold.ttf")))

VIDEO_URL = "https://youtu.be/mB2uGF6P7OY"


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def cover_pdf(sha: str, short: str) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    width, height = A4
    c.setFont("NanumBold", 22)
    c.drawString(22 * mm, height - 45 * mm, "틈 (Tieum)")
    c.setFont("Nanum", 11)
    c.drawString(22 * mm, height - 56 * mm, "여백이 사라질 때만 말을 거는 개인 일정 비서")
    c.setFont("Nanum", 9.5)
    rows = [
        ("출품", "2026 LangChain Personal Agent Hackathon · 팀 틈"),
        ("고정 커밋", f"tag submission = {sha}"),
        ("시연 영상", VIDEO_URL),
        ("재현", "tieum demo (8/8) · tieum baseline (개입 3/8 vs 8/8) · pytest 71 passed"),
        ("구성", "00 표지+설명서+실행기록 · 01 설명서 10쪽 · 02 실행 기록 8건 · 03 제출 안내"),
        ("", "04 전체 소스 ZIP · 05 3분 영상 대본"),
    ]
    y = height - 80 * mm
    for key, value in rows:
        if key:
            c.setFont("NanumBold", 9.5)
            c.drawString(22 * mm, y, key)
        c.setFont("Nanum", 9.5)
        c.drawString(45 * mm, y, value)
        y -= 9 * mm
    c.setFont("Nanum", 8)
    c.drawString(22 * mm, 18 * mm, "개인 식별 정보·회사명은 코드·데이터·문서에 포함하지 않았습니다(가상 인물).")
    c.showPage()
    c.save()
    return buf.getvalue()


def all_in_one(manual: Path, records: Path, sha: str) -> bytes:
    writer = PdfWriter()
    writer.append(PdfReader(io.BytesIO(cover_pdf(sha, sha[:7]))))
    writer.append(PdfReader(str(manual)))
    writer.append(PdfReader(str(records)))
    writer.add_metadata({"/Title": "틈 (Tieum) — 제출물", "/Author": "팀 틈"})
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


GUIDE = """# 틈 (Tieum) — 제출 안내 / Submission Guide

**2026 LangChain Personal Agent Hackathon (AIFactory) — 3차 보완본 (2026-12-13)**

| 항목 | 내용 |
| --- | --- |
| 작품명 | 틈 (Tieum) — 여백이 사라질 때만 말을 거는 개인 일정 비서 |
| 팀명 | 팀 틈 |
| 소스 저장소 | https://github.com/jackhyunwoo/tieum |
| 제출 시점 고정 커밋 | tag `submission` = `{sha}` (`main`) |
| 시연 영상 (3분 이내) | {video} |
| 기술 | LangChain Deep Agents 0.7.48 · LangGraph 1.3 · Python 3.12 |

## 이 ZIP에 들어 있는 파일

| 파일 | 내용 |
| --- | --- |
| `00-tieum-submission-all.pdf` | 표지 + 10쪽 설명서 + 실행 기록 8건 (한 파일) |
| `01-manual-10pages.pdf` | 10쪽 설명서 (문제·사용 전후·Deep Agents 단계·비교군·한계) |
| `02-run-records-8.pdf` | 핵심 실행 기록 8건 전문 (행동 2 · 침묵 4 · 보류 2) |
| `03-submission-guide.md` | 이 문서 |
| `04-source-tieum-{short}.zip` | 고정 커밋의 전체 소스 (README · 예제 데이터 · 테스트 포함) |
| `05-video-script-3min.md` | 3분 영상 대본 |

## 30초 안에 재현하기

```bash
git clone https://github.com/jackhyunwoo/tieum && cd tieum
git checkout submission
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
tieum demo          # API 키 없이 8장면 재생 — 판단 8건과 실행 폴더 생성
tieum baseline      # 같은 8장면을 정책 OFF(항상 알림)로 한 번 더 → 비교표
pytest -q           # 71 passed
```

`tieum demo` 는 외부 API 키 없이 동작합니다(로컬 사건 재생). 실행 결과는 `runs/` 아래에 사건별
`run.md` 로 남고, `02-run-records-8.pdf` 가 그 전문입니다. `tieum baseline` 은
`runs/baseline/comparison.json` 과 `docs/정책off-비교군.md` 를 실행 결과에서 생성합니다.

## 이 작품이 하는 일 (한 문장)

회의 장소나 시간이 바뀌었을 때 **이동 시간까지 계산해 내 여백이 줄었는지 먼저 알아채고**,
줄었으면 바로 쓸 수 있는 변경점 일정표와 회신 초안을 만들어 두는 개인 비서. 줄지 않았으면
말을 걸지 않습니다.

## 이번 보완에서 추가한 것 — 비교군

같은 8장면을 **정책 계층만 끈** 상태(항상 알림)로 한 번 더 돌렸습니다. 사건·캘린더·프로필·도구
9종·승인 게이트·기록은 동일하고, 중복·해결(취소)·조용시간·양수 여백 판정만 껐습니다.

| 지표 (실측) | 정책 ON (틈) | 정책 OFF (항상 알림) |
| --- | --- | --- |
| 사용자에게 지금 말을 건 장면 | **3 / 8** | 8 / 8 |
| 알림을 미룬 장면(조용시간) | 1 | 0 |
| 조용히 넘긴 장면 | 4 | 0 |
| 승인 후 실제 발송 | 2 | 7 |
| 만들어진 결과물 | 7 | 16 |

정책 OFF가 말을 건 8장면 중 **5장면은 정책 ON이 일부러 넘긴 사건**입니다(여백 충분 2 · 중복 1 ·
이미 취소 1 · 조용시간 1). 05장면은 두 실행 모두 사용자가 발송을 거절해 실제 발송이 없었습니다
(승인 게이트는 양쪽에 그대로 켜져 있습니다). 즉 침묵은 무행동이 아니라 **막은 기록**이고, 막은 이유는 설명서 7.5장과
`docs/정책off-비교군.md` 표에 남습니다. 테스트 `tests/test_baseline.py` 가 이 집계를 검사합니다.

## 이번 보완(2026-12-13) — 심사위원 30초 검증 구조

설명서 1–2쪽과 README 상단을 "30초에 확인되는 순서"로 재배치했습니다. **코드·데이터·테스트 변경은 0줄**이고
`pytest` 71개는 그대로 통과합니다.

1. 제목·첫 문단: "사용자의 정책을 학습하고 필요한 순간에만 행동하는 개인 에이전트, 틈(Tieum)" + 3/8 vs 8/8 요약
2. **개입하지 않아야 할 상황 5장면** 표(01·03·04·06·07b)와 데모 핵심 2장면(올바른 개입 02·07a / 올바른 무개입 03·04)
3. `3/8 vs 8/8` 비교 실험표 — `runs/baseline/comparison.json` 실측 그대로
4. `pytest` 71개를 7개 파일 성격별로 분류한 표(`--collect-only -q` 실측)
5. Deep Agents 근거(`deepagents>=0.7.48`)와 그래프 흐름을 첫 쪽에 배치

## 심사 기준 대응

| 기준 | 근거 |
| --- | --- |
| 실제 유용성 | `runs/*/plan-*.md` (변경점 표시 일정표) · `runs/*/reply-*.md` (회신 초안). 사용 전 10~15분 → 승인 버튼 하나 |
| 판단 정확성 | 정책 OFF 비교군 대비 **3/8 vs 8/8**. 중복·이미 취소·영향 없는 변경·조용시간에는 개입하지 않음 |
| 작업 완수 | Deep Agents 그래프가 원문 조회 → 이동 시간 계산 → 판단 → 결과 파일 작성까지 연결. `tieum demo` 로 8장면 재현 |
| 개인화 | 같은 사건(3/17 킥오프 장소 변경)을 기본 선호와 `data/profile.fast.json`(자차·버퍼 10분)으로 돌리면 `acted` → `silent` (07a/07b) |
| 통제 · 추적 | 외부 행동은 `interrupt_on` 승인 게이트 + 정책 검증. 승인 거절(`held`/`approval_rejected`)과 조용시간(`held`/`quiet_hours`)이 기록에 남음 |

## 재현 검증용 참고

- 실행 기록에는 입력 사건, 참조한 원문, 도구 호출 인자, 판단 코드가 순서대로 남습니다.
- 개인정보·회사명·API 키는 코드·데이터·문서에 포함하지 않았습니다(가상 인물 프로필 사용).
- 기본 실행은 카세트 재생이며, 카세트가 사람이 쓴 대본임을 README·설명서에 명시했습니다.
  `--live`(실제 모델) 경로는 준비했지만 API 키가 없어 실검증하지 못했습니다.
- 3분 영상은 1차 제출본 기준으로 녹화되어 화면에 `pytest 65 passed` 가 나옵니다. 보완본은 71개이며
  영상의 `tieum demo` 화면과 판단 8건은 동일합니다.
"""


def main() -> int:
    sha = git("rev-parse", "submission")
    short = sha[:7]
    staging = WORK / f"tieum-submission-{short}"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    manual = ROOT / "docs" / "submission" / "설명서-10쪽.pdf"
    records = ROOT / "docs" / "submission" / "핵심-실행기록-8건.pdf"
    (staging / "00-tieum-submission-all.pdf").write_bytes(all_in_one(manual, records, sha))
    shutil.copy2(manual, staging / "01-manual-10pages.pdf")
    shutil.copy2(records, staging / "02-run-records-8.pdf")
    (staging / "03-submission-guide.md").write_text(
        GUIDE.format(sha=sha, short=short, video=VIDEO_URL), encoding="utf-8"
    )
    source_zip = staging / f"04-source-tieum-{short}.zip"
    with source_zip.open("wb") as fh:
        subprocess.run(["git", "archive", "--format=zip", "submission"], cwd=ROOT, check=True, stdout=fh)
    shutil.copy2(ROOT / "docs" / "submission" / "영상-대본-3분.md", staging / "05-video-script-3min.md")

    target = WORK / f"tieum-submission-{short}.zip"
    if target.exists():
        target.unlink()
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(staging.iterdir()):
            z.write(path, f"tieum-submission/{path.name}")

    print(f"zip: {target}")
    for path in sorted(staging.iterdir()):
        print(f"  {path.name:<32} {path.stat().st_size/1024:9.1f} KB")
    print(f"  total {target.stat().st_size/1024:9.1f} KB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
