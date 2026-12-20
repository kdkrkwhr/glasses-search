"""Frozen head links and generated payloads from moatown-map-ai-context-brief
(8d54c01 worktree, 2026-12-20). No checkout, build or network required.
"""
import json
import unittest
from datetime import date

from glasses.brief import read_brief
from glasses.transport import Response

PAGES = {
    "map": (
        '<link rel="canonical" href="https://moatownmap.com/">'
        '<link id="context-brief" rel="alternate" type="application/json" title="AI 컨텍스트 브리프" href="/briefs/index.json">',
        r'''{
  "version": 1,
  "page_url": "https://moatownmap.com/",
  "title": "서울 모아타운 현황지도",
  "summary": "서울시 모아타운 선정 대상지와 공개 사업구역 자료를 지도에서 탐색하세요.",
  "type": "map",
  "snapshot_date": "2026-12-19",
  "coverage": "partial",
  "source_url": "https://moatownmap.com/moatown-data/latest.json",
  "town_count": 144,
  "zone_count": 341,
  "limitations": [
    "2026-03-31 명부와 확인된 취소 자료에 근거한 초기 자료이며, 현재 전체 명부가 아닙니다.",
    "확인된 후속 공식 선정 일부를 추가했습니다. 최신 전체 선정·정정, 전체 사업구역 상세와 경계는 전수 확인하지 못했습니다.",
    "서울시 공간자료와 고시 도면에서 확인한 참고 경계를 표시합니다. 개별 필지의 법정 구역 포함 여부는 관할 기관의 최신 고시로 확인해야 합니다."
  ],
  "latest_check": {
    "source_url": "https://moatownmap.com/moatown-data/updates/checks.json",
    "checked_at": "2026-12-20T07:03:39+09:00",
    "sources_checked": 11,
    "sources_failed": 5,
    "published_changes": 4
  }
}''',
    ),
    "news": (
        '<link rel="canonical" href="https://moatownmap.com/news.html">'
        '<link id="context-brief" rel="alternate" type="application/json" title="AI 컨텍스트 브리프" href="/briefs/news.json">',
        r'''{
  "version": 1,
  "page_url": "https://moatownmap.com/news.html",
  "title": "사업 소식 · 모아타운 현황지도",
  "summary": "서울 모아타운 공식 자료와 언론 보도를 발행일과 대상지별로 확인하세요.",
  "type": "news",
  "official": {
    "source_url": "https://moatownmap.com/moatown-data/news/official.json",
    "collected_on": "2026-12-20",
    "latest": {
      "id": "official-c985aeffc112fdc6",
      "title": "자양1동 226-1 A-3구역 정비사업전문관리업자 입찰 내역 공고",
      "source_url": "https://cleanup.seoul.go.kr/service/opendata/othbcDocInput/RecentlscrOpen.do?cafeId=215900001568N81&searchCode=SJ&searchValue=%EC%A0%95%EB%B9%84%EC%82%AC%EC%97%85%EC%A0%84%EB%AC%B8%EA%B4%80%EB%A6%AC%EC%97%85%EC%9E%90%20%EC%9E%85%EC%B0%B0%20%EB%82%B4%EC%97%AD%20%EA%B3%B5%EA%B3%A0",
      "published_on": "2026-12-18",
      "verified_on": "2026-12-20"
    }
  },
  "media": {
    "source_url": "https://moatownmap.com/moatown-data/news/media.json",
    "collected_on": "2026-12-19",
    "latest": {
      "id": "media-4a72ea9c61002f16",
      "title": "면목동 86-3 모아타운 4개 구역 사업시행인가 보도",
      "source_url": "https://ww4.asiatoday.co.kr/kn/view.php?key=20261218010007600",
      "published_on": "2026-12-18",
      "verified_on": "2026-12-19"
    }
  }
}''',
    ),
    "qa": (
        '<link rel="canonical" href="https://moatownmap.com/qa.html">'
        '<link id="context-brief" rel="alternate" type="application/json" title="AI 컨텍스트 브리프" href="/briefs/qa.json">',
        r'''{
  "version": 1,
  "page_url": "https://moatownmap.com/qa.html",
  "title": "모아타운 Q&A · 서울 모아타운 현황지도",
  "summary": "모아타운 사업 단계, 조합과 정비업체의 역할, 업체 선정과 추정분담금을 문답으로 알아보고 지도에서 우리 구역의 근거 자료를 확인하세요.",
  "type": "qa",
  "topics": [
    {
      "topic": "모아타운 처음 보기",
      "section_url": "https://moatownmap.com/qa.html#basics",
      "checked_on": "2026-11-26",
      "question": "모아타운과 모아주택은 어떻게 다른가요?",
      "excerpt": "모아주택은 저층 주택가에서 이웃한 땅의 소유자들이 필지를 모아 블록 단위로 주택을 새로 짓는 사업이에요. 모아타운은 이런 사업이 모여 있는 동네에서 도로·공원·주차장처럼 함께 쓸 시설까지 계획하는 범위예요.",
      "source_label": "공식 자료 · 서울시 모아주택·모아타운 정책 소개",
      "source_url": "https://news.seoul.go.kr/citybuild/moa-housing-town/policy/overview"
    },
    {
      "topic": "내 동네 지도에서 확인하기",
      "section_url": "https://moatownmap.com/qa.html#on-the-map",
      "checked_on": "2026-11-26",
      "question": "우리 집이 모아타운 경계 안에 있는지 어떻게 확인하나요?",
      "excerpt": "주소를 조회하면 해당 위치가 지도에 수록된 참고 외곽 안인지, 밖인지 알 수 있어요. 경계에서 5m 이내면 따로 안내합니다. 외곽 자료가 없는 대상지는 판정을 보류해요.",
      "source_label": "고시문 예시 · 토지이음 신월동 관리계획 고시·지형도면",
      "source_url": "https://www.eum.go.kr/web/gs/gv/gvGosiDet.jsp?seq=584443"
    },
    {
      "topic": "조합 운영과 업체 선정",
      "section_url": "https://moatownmap.com/qa.html#association",
      "checked_on": "2026-11-30",
      "question": "조합과 정비사업전문관리업체는 각각 무슨 일을 하나요?",
      "excerpt": "조합 방식의 가로주택정비사업에서는 조합이 사업을 추진해요. 조합은 조합원 명부와 회계를 관리하고, 총회를 열어 의결이 필요한 안건을 조합원에게 물어요.",
      "source_label": "공식 자료 · 소규모주택정비법 제21조",
      "source_url": "https://www.law.go.kr/%EB%B2%95%EB%A0%B9/%EB%B9%88%EC%A7%91%EB%B0%8F%EC%86%8C%EA%B7%9C%EB%AA%A8%EC%A3%BC%ED%83%9D%EC%A0%95%EB%B9%84%EC%97%90%EA%B4%80%ED%95%9C%ED%8A%B9%EB%A1%80%EB%B2%95/%EC%A0%9C21%EC%A1%B0"
    }
  ]
}''',
    ),
    "town": (
        '<link rel="canonical" href="https://moatownmap.com/towns/mt-202603-public-010/">'
        '<link id="context-brief" rel="alternate" type="application/json" title="AI 컨텍스트 브리프" href="/briefs/towns/mt-202603-public-010/index.json">',
        r'''{
  "version": 1,
  "page_url": "https://moatownmap.com/towns/mt-202603-public-010/",
  "type": "town",
  "title": "중랑구 · (시범2호)면목동 86-3",
  "summary": "관리계획 단계는 ‘관리계획 변경고시’입니다.",
  "town_id": "mt-202603-public-010",
  "snapshot_date": "2026-12-19",
  "coverage": "partial",
  "source_url": "https://moatownmap.com/moatown-data/snapshots/2026-12-18/towns.json",
  "stage": {
    "value": "관리계획 변경고시",
    "source_url": "https://www.seoul.go.kr/func/seoulsibo/fileDownload.do?fileName=seoulsibo_20261209163324_30732.pdf#page=87",
    "source_as_of": "2026-12-10",
    "checked_on": "2026-12-10",
    "scope": "(시범2호)면목동 86-3"
  },
  "recent_official": {
    "id": "official-c6718a1319aef6d5",
    "title": "면목동 86-3, 면목역 4개 구역 계획 1,904세대·임대 310세대로 변경",
    "source_url": "https://www.seoul.go.kr/func/seoulsibo/fileDownload.do?fileName=seoulsibo_20261209163324_30732.pdf#page=87",
    "published_on": "2026-12-10",
    "verified_on": "2026-12-10"
  }
}''',
    ),
    "zone": (
        '<link rel="canonical" href="https://moatownmap.com/towns/mt-202603-public-010/mz-seoul-11000uq120ps202505310440/">'
        '<link id="context-brief" rel="alternate" type="application/json" title="AI 컨텍스트 브리프" href="/briefs/towns/mt-202603-public-010/mz-seoul-11000uq120ps202505310440/index.json">',
        r'''{
  "version": 1,
  "page_url": "https://moatownmap.com/towns/mt-202603-public-010/mz-seoul-11000uq120ps202505310440/",
  "type": "zone",
  "title": "중랑구 · (시범2호)면목동 86-3 · 면목역 6구역 가로주택정비사업",
  "summary": "사업 추진 단계는 ‘사업시행계획인가’입니다.",
  "town_id": "mt-202603-public-010",
  "zone_id": "mz-seoul-11000uq120ps202505310440",
  "snapshot_date": "2026-12-19",
  "coverage": "partial",
  "source_url": "https://moatownmap.com/moatown-data/snapshots/2026-12-19/zones.json",
  "stage": {
    "value": "사업시행계획인가",
    "source_url": "https://cleanup.seoul.go.kr/service/opendata/othbcDocInput/RecentlscrOpen.do?cafeId=260900000932H68&searchCode=SJ&searchValue=%EC%82%AC%EC%97%85%EC%8B%9C%ED%96%89%EA%B3%84%ED%9A%8D%EC%9D%B8%EA%B0%80%20%EC%95%8C%EB%A6%BC",
    "source_as_of": "2026-12-17",
    "checked_on": "2026-12-19"
  },
  "recent_official": {
    "id": "official-afc703b4673df2cd",
    "title": "면목역6구역 사업시행계획인가 알림 공개",
    "source_url": "https://cleanup.seoul.go.kr/service/opendata/othbcDocInput/RecentlscrOpen.do?cafeId=260900000932H68&searchCode=SJ&searchValue=%EC%82%AC%EC%97%85%EC%8B%9C%ED%96%89%EA%B3%84%ED%9A%8D%EC%9D%B8%EA%B0%80%20%EC%95%8C%EB%A6%BC",
    "published_on": "2026-12-18",
    "verified_on": "2026-12-19"
  }
}''',
    ),
}


class PublicFormatTests(unittest.TestCase):
    def load(self, kind):
        html, payload = PAGES[kind]
        record = json.loads(payload)
        url = record["page_url"]
        endpoint = "https://moatownmap.com" + html.split('href="')[-1].split('"')[0]
        routes = {
            url: Response(200, {"content-type": "text/html"}, ("<head>" + html + "</head>").encode()),
            endpoint: Response(200, {"content-type": "application/json"}, payload.encode()),
        }
        brief = read_brief(url, lambda address, *_: routes.pop(address))
        self.assertFalse(routes)
        self.assertEqual(brief.kind, kind)
        self.assertEqual((brief.title, brief.summary), (record["title"], record["summary"]))
        return brief, record

    def test_r3_map_is_partial_and_check_log_is_not_a_fact_date(self):
        brief, data = self.load("map")
        self.assertTrue(brief.partial)
        self.assertEqual(brief.snapshot_date, date(2026, 12, 19))
        self.assertEqual(brief.evidence[0].url, data["source_url"])
        self.assertIsNone(brief.evidence[0].checked_on)

    def test_r3_town_and_zone_keep_stage_proof(self):
        for kind in ("town", "zone"):
            brief, data = self.load(kind)
            proof = data["stage"]
            self.assertEqual(brief.evidence[0].url, proof["source_url"])
            self.assertEqual(str(brief.evidence[0].checked_on), proof["checked_on"])
            self.assertTrue(brief.partial)

    def test_r3_news_keeps_two_independent_checks(self):
        brief, data = self.load("news")
        for i, feed in enumerate(("official", "media")):
            item = data[feed]["latest"]
            self.assertEqual(brief.evidence[i].url, item["source_url"])
            self.assertEqual(str(brief.evidence[i].checked_on), item["verified_on"])

    def test_r3_qa_uses_each_topic_date(self):
        brief, data = self.load("qa")
        self.assertEqual([(e.url, str(e.checked_on)) for e in brief.evidence],
                         [(t["source_url"], t["checked_on"]) for t in data["topics"]])
