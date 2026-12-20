# glasses-search

[English](../README.md) | **한국어** | [日本語](README.ja.md) | [简体中文](README.zh-CN.md) | [Español](README.es.md) | [Português (Brasil)](README.pt-BR.md)

웹사이트가 직접 게시한 페이지 요약을 **32칸 × 8줄 스마트 안경 시뮬레이터**에서 읽을 수 있습니다. 페이지 URL을 입력하면 제목, 요약, 출처와 게시자가 해당 정보를 확인한 날짜를 표시합니다. AI 모델 없이 로컬에서 실행됩니다.

현재 버전은 터미널과 데스크톱 창에서 실행할 수 있는 실험용 MVP입니다. [DeviceAdapter](../glasses/display.py)는 화면 한 장을 기기에 전달하는 인터페이스입니다. 실제 안경과 SDK 연동은 아직 구현하거나 검증하지 않았습니다.

## 오프라인으로 시작하기

저장소 루트에서 다음 명령을 실행하세요. Python 표준 라이브러리만 사용하며 Python 3.13에서 동작을 확인했습니다. [가상 사이트 세 곳](../glasses/samples.py)의 예시는 인터넷 연결 없이 볼 수 있습니다.

```sh
python -B -m glasses --demo library
python -B -m glasses --demo trail
python -B -m glasses --demo museum --size 24x6
```

도서관 예시에는 확인일이 있습니다. 산책로 예시에는 확인일이 없어 `확인일 미상`으로 표시됩니다.

Tk와 그래픽 화면을 사용할 수 있는 환경에서는 다음 명령으로 데스크톱 시뮬레이터를 엽니다.

```sh
python -B -m glasses
```

공개 HTTPS 페이지 주소를 붙여 넣고 **읽기**를 누르세요. **복사**로 페이지나 출처의 전체 주소를 복사할 수 있습니다. 터미널에서는 `python -B -m glasses "PAGE_URL"`의 `PAGE_URL`을 실제 페이지 주소로 바꾸세요.

- 화면 크기는 `24x6`, `32x8`(기본), `40x10` 중에서 선택합니다. **요약** 화살표나 Page Up/Down으로 긴 요약을 끝까지 읽고, **출처** 화살표나 Alt + ←/→로 출처만 바꿉니다. **반투명 창**을 열면 같은 화면을 별도 창에서 볼 수 있습니다. Esc로 닫습니다.
- **최근 저장본**은 온라인에서 마지막으로 읽은 브리프 한 건을 메모리에서 다시 엽니다. 앱을 닫으면 사라집니다. 저장본 옆 시각은 조회 시각입니다. 새 요청에 실패하면 해당 오류를 표시합니다.
- Windows에서 **화면 낭독**은 현재 화면을 읽어 줍니다. **음성 명령**은 버튼을 누를 때만 마이크로 명령 하나를 듣습니다. 두 기능 모두 Windows의 로컬 음성 구성 요소를 사용합니다. 명령에는 한국어 또는 미국 영어 인식기가 필요합니다. 한국어 명령은 `다음`, `이전`, `다음 출처`, `이전 출처`, `읽어 줘`입니다.

## 공개 페이지 연동 확인

```sh
python -B -m glasses --check https://moatownmap.com/ https://moatownmap.com/qa.html
```

[검사 명령](../glasses/check.py)은 실제로 네트워크에 접속합니다. 입력 순서대로 각 URL의 HTTP 상태, 소요 시간(밀리초), 검사 결과를 JSON 한 줄씩 출력합니다. 하나라도 실패하면 종료 코드는 1입니다. 박물관 예시는 별도의 [HTML 페이지](../examples/museum/index.html)와 [JSON 브리프](../examples/museum/guide.json)로 구성했습니다. 게시하려면 JSON의 `https://museum.example/`을 사이트의 실제 대표 페이지 주소로 바꾸세요.

## 사이트에서 브리프 게시하기

‘AI 컨텍스트 브리프’는 작업용 명칭입니다. 이 프로젝트는 v1 형식을 실험적 규약으로 다루며 공인 표준을 전제하지 않습니다. [리더](../glasses/brief.py)는 최초 HTML의 `<head>`에서 브리프를 명시한 링크 하나를 찾습니다. JavaScript를 실행하거나 파일 경로를 추측하지 않습니다.

```html
<link rel="canonical" href="https://books.example/visit/hours">
<link id="context-brief" rel="alternate" type="application/json" href="/notes/open.json">
```

이 가상 사이트의 `/notes/open.json`은 UTF-8로 인코딩한 `application/json` 응답을 반환합니다.

```json
{
  "version": 1,
  "page_url": "https://books.example/visit/hours",
  "type": "library",
  "title": "달빛 도서관",
  "summary": "평일 저녁 9시까지 엽니다. 반납함은 정문 오른쪽에 있습니다.",
  "source_url": "https://books.example/guide#hours",
  "checked_on": "2026-12-18"
}
```

`version`은 정수 `1`이어야 합니다. `page_url`은 HTML의 대표 주소(canonical)와 일치해야 하며, 대표 주소가 없으면 최종 페이지 URL과 대조합니다. `type`, `title`, `summary`는 비어 있지 않은 문자열이어야 합니다. 사이트마다 고유한 유형을 정의할 수 있습니다. `source_url`과 `checked_on`은 선택 항목입니다.

## 화면 읽는 법

- 각 출처에는 해당 항목의 확인일(`YYYY-MM-DD`)을 함께 표시합니다. 누락된 값은 미상으로 남깁니다. 확인일이 미래이거나 30일 넘게 지난 경우, 또는 자료가 일부만 수록된 경우에는 경고를 표시합니다. 정보의 사실 여부를 독립적으로 검증하지는 않습니다.
- `snapshot_date`는 데이터 수록 기준일입니다. 단계는 `stage.checked_on`, 소식은 해당 항목의 `verified_on`, 문답은 각 주제의 `checked_on`을 확인일로 사용합니다.
- 브리프 없음, 버전 미지원, 잘못된 데이터, 페이지 불일치, 요청 차단, 네트워크 실패를 구분해 안내합니다.

## 네트워크 제한과 테스트

[HTTP 클라이언트](../glasses/transport.py)는 공개 HTTPS 주소의 443번 포트만 사용합니다. 브리프 링크와 리디렉션은 원래 페이지와 같은 출처로 제한합니다. 인용한 원문은 다른 사이트에 있어도 되며 자동으로 열지 않습니다. 요청당 제한 시간은 8초이고 리디렉션은 리소스별 최대 3회입니다. 압축하지 않은 UTF-8 응답만 받으며 HTML은 512 KiB, JSON은 64 KiB까지 허용합니다.

```sh
python -B -m unittest discover -s tests -v
```

오프라인 테스트는 [링크 발견과 검증](../tests/test_brief.py), [모아타운 5개 유형](../tests/test_moatown.py), [네트워크 제한](../tests/test_transport.py), [화면 배치와 조작](../tests/test_display.py)을 검사합니다. Tk나 그래픽 화면이 없으면 Tk 테스트는 건너뜁니다.
