# -*- coding: utf-8 -*-
"""초6 핵심 어휘 60일 완성 · 복습 퀴즈 웹페이지 검증 (Playwright · Chromium).

- 로컬(index.html) 또는 배포 URL(--url)을 열어 화면·저장소·전체 180문항을 실제 UI로 검증
- 추가 기능: 처음부터 다시 풀기(확인 모달), 틀린 문제만 다시 풀기, 학년별 localStorage 키
- 390px(폰)·320px(작은 폰)·820px(태블릿) 가로 넘침, JS 오류 0건 확인
"""
import argparse
import http.server
import json
import os
import socketserver
import sys
import threading

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "vocab_book_g6"))
import build_web  # noqa: E402

SHOTS = os.path.join(HERE, "shots")
os.makedirs(SHOTS, exist_ok=True)
FONT_DIR = os.path.join(ROOT, "hanja_build", "shared", "fonts")

DATA = build_web.slim()
TITLE = "초6 핵심 어휘 60일 완성 · 복습 퀴즈"
FOOT = "엄마표 학습 자료실 · 술술 풀리는 한자"
STATE_KEY = "sulsul_vocab_g6_state_v1"
OTHER_KEY = "sulsul_vocab_g5_state_v2"


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path.startswith("/__fonts/"):
            fp = os.path.join(FONT_DIR, os.path.basename(self.path))
            if os.path.exists(fp):
                data = open(fp, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "font/ttf")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self.send_error(404)
            return
        super().do_GET()


def start_server():
    handler = lambda *a, **kw: Quiet(*a, directory=HERE, **kw)
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{port}/index.html"


TEST_FONT_CSS = """
@font-face{font-family:'Pretendard';font-weight:100 900;src:url('/__fonts/NotoSansKR-var.ttf') format('truetype');}
@font-face{font-family:'Jua';font-weight:400;src:url('/__fonts/NotoSansKR-Bold.ttf') format('truetype');}
"""


USE_TEST_FONTS = True


def add_fonts(page):
    if not USE_TEST_FONTS:
        return
    try:
        page.add_style_tag(content=TEST_FONT_CSS)
    except Exception:
        pass


def overflow(page, label, results):
    d = page.evaluate("""() => {
      const de = document.documentElement, vw = window.innerWidth, bad = [];
      document.querySelectorAll('body *').forEach(el => {
        const r = el.getBoundingClientRect();
        if (r.width > 0 && (r.right > vw + 0.6 || r.left < -0.6)) {
          const cs = getComputedStyle(el);
          if (cs.position === 'fixed') return;
          bad.push(el.tagName + '.' + el.className + ' [' + Math.round(r.left) + ',' + Math.round(r.right) + ']');
        }
      });
      return { vw, sw: de.scrollWidth, bad: bad.slice(0, 6) };
    }""")
    ok = d["sw"] <= d["vw"] and not d["bad"]
    results.append((f"overflow {label}", ok, d))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=None)
    args = ap.parse_args()
    global USE_TEST_FONTS
    USE_TEST_FONTS = args.url is None
    httpd = None
    if args.url:
        url = args.url
    else:
        httpd, url = start_server()

    results = []
    console_errors = []
    page_errors = []

    def ok(name, cond, detail=""):
        results.append((name, bool(cond), detail))
        if not cond:
            print("FAIL:", name, detail)

    def state(page):
        raw = page.evaluate(f"localStorage.getItem('{STATE_KEY}')")
        return json.loads(raw) if raw else None

    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  locale="ko-KR", timezone_id="Asia/Seoul")
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: page_errors.append(str(e)))
        page.goto(url, wait_until="networkidle")
        add_fonts(page)
        page.wait_for_timeout(200)

        # ---- 1. 홈 ----
        ok("title", page.title() == TITLE, page.title())
        body = page.inner_text("body")
        ok("no 겨울방학", "겨울방학" not in page.content())
        ok("footer", FOOT in body)
        ok("hero title", "핵심 어휘" in body and "복습 퀴즈" in body)
        ok("60 day tiles", page.locator(".day-tile").count() == 60, page.locator(".day-tile").count())
        ok("4 parts", page.locator(".part").count() == 4)
        ok("hero ring 0/60", "0/60" in page.inner_text(".hero-ring").replace("\n", ""))
        ok("180 stat", "180" in page.inner_text(".hero-stats"))
        ok("reset button on home", page.locator(".btn-reset").count() == 1)
        # ---- 1b. 홈 하단 2단 링크 표준 레이아웃 (KMONG_URL 활성 · 크몽 승인) ----
        BLOG = "https://blog.naver.com/narcoticsh"
        VIDEO = "https://www.youtube.com/@sulsul_hanja"
        KMONG = "https://kmong.com/@술술풀리는한자"
        blog = page.locator("a#blog-link")
        vid = page.locator("a#video-link")
        km = page.locator("a#kmong-link")
        ok("blog link on home", blog.count() == 1)
        ok("video link on home", vid.count() == 1)
        ok("kmong link in dom", km.count() == 1)
        if blog.count() == 1 and vid.count() == 1 and km.count() == 1:
            ok("blog link label", blog.inner_text().strip() == "📖 PDF 학습 자료실", blog.inner_text())
            ok("blog link href", blog.get_attribute("href") == BLOG, blog.get_attribute("href"))
            ok("blog link new tab noreferrer", blog.get_attribute("target") == "_blank" and blog.get_attribute("rel") == "noopener noreferrer",
               (blog.get_attribute("target"), blog.get_attribute("rel")))
            ok("video link label", vid.inner_text().strip() == "▶ 영상 보기", vid.inner_text())
            ok("video link href", vid.get_attribute("href") == VIDEO, vid.get_attribute("href"))
            ok("video link new tab noreferrer", vid.get_attribute("target") == "_blank" and vid.get_attribute("rel") == "noopener noreferrer",
               (vid.get_attribute("target"), vid.get_attribute("rel")))
            ok("kmong link visible (KMONG_URL active)", km.evaluate("el => el.hidden") is False
               and km.evaluate("el => getComputedStyle(el).display") != "none" and km.is_visible(),
               (km.evaluate("el => el.hidden"), km.is_visible()))
            ok("kmong link label", km.inner_text().strip() == "🛒 PDF 교재 구매", km.inner_text())
            ok("kmong link href", km.get_attribute("href") == KMONG, km.get_attribute("href"))
            ok("kmong link new tab noreferrer", km.get_attribute("target") == "_blank" and km.get_attribute("rel") == "noopener noreferrer",
               (km.get_attribute("target"), km.get_attribute("rel")))
            order = page.evaluate("""() => {
              const q = s => document.querySelector(s);
              const r = el => el.getBoundingClientRect();
              const blog = q('#blog-link'), vb = q('#video-link'), kb = q('#kmong-link');
              const b = r(blog), v = r(vb), k = r(kb);
              const res = r(q('.btn-reset')), p = r(q('.parts')), f = r(q('.home-foot'));
              const lines = el => { const rg = document.createRange(); rg.selectNodeContents(el);
                const rects = [...rg.getClientRects()].filter(x => x.width > 0 && x.height > 0);
                const tops = []; rects.forEach(x => { if (!tops.some(t => Math.abs(t - x.top) < 2)) tops.push(x.top); }); return tops.length; };
              return {
                blog_above_video: b.bottom <= v.top + 1,
                blog_full: Math.abs(b.width - (k.right - v.left)) < 1.5,
                video_kmong_side_by_side: Math.abs(v.top - k.top) < 1.5 && v.right <= k.left + 0.6
                    && Math.abs(v.width - k.width) < 1.5,
                video_one_line: lines(vb) == 1 && vb.scrollWidth <= vb.clientWidth + 1 && v.height <= 58,
                kmong_one_line: lines(kb) == 1 && kb.scrollWidth <= kb.clientWidth + 1 && k.height <= 58,
                kmong_visible: k.width > 0 && k.height > 0,
                before_reset: Math.max(v.bottom, k.bottom) < res.top,
                after_parts: b.top > p.bottom,
                above_foot: Math.max(v.bottom, k.bottom) < f.top
              };
            }""")
            ok("2-row footer layout (390)", all(order.values()), order)
            html_src = page.content()
            ok("footer constants at script top", ("const BLOG_URL = '" + BLOG + "';") in html_src
               and ("const VIDEO_URL = '" + VIDEO + "';") in html_src
               and ("const KMONG_URL = '" + KMONG + "';") in html_src
               and "const BOOK_URL" not in html_src)

        ok("no wrong cta when empty", page.locator('[data-act="wrong-quiz"]').count() == 0)
        page.screenshot(path=os.path.join(SHOTS, "01_home_390.png"), full_page=True)

        # ---- 2. Day 1 카드 ----
        page.locator('.day-tile[data-day="1"]').click()
        page.wait_for_timeout(150)
        w0 = DATA[0]["words"][0]
        card = page.inner_text(".word-card")
        ok("card word", w0["w"] in card and w0["m"] in card and w0["e"] in card, card[:200])
        ok("card tag badge", "비슷" in page.inner_text(".wc-tagbd") and w0["tag"][1] in page.inner_text(".wc-tagbd"),
           page.inner_text(".wc-tagbd"))
        page.screenshot(path=os.path.join(SHOTS, "02_day01_card_390.png"), full_page=True)

        page.locator('[data-act="toggle-learn"]').click()
        page.wait_for_timeout(120)
        st = state(page)
        ok("state key single", page.evaluate("Object.keys(localStorage)") == [STATE_KEY],
           page.evaluate("Object.keys(localStorage)"))
        ok("learned stored", st and "d01_1" in st["learned"], st)
        ok("card advanced to 2", "소스라치다" in page.inner_text(".wc-word"))

        page.locator('[data-act="go-home"]').first.click()
        page.wait_for_timeout(120)
        page.locator('.day-tile[data-day="31"]').click()
        page.wait_for_timeout(150)
        h = page.inner_text(".word-card")
        w31 = DATA[30]["words"][0]
        ok("hanja card", w31["h"] in h and w31["n"] in h and w31["w"] in h, h[:160])
        ok("hanja css", page.locator(".wc-hanja").count() == 1)
        page.screenshot(path=os.path.join(SHOTS, "03_day31_hanja_card_390.png"), full_page=True)

        # ---- 3. Day 1 퀴즈: 1번 일부러 오답, 2·3번 정답 ----
        page.locator('[data-act="go-home"]').first.click()
        page.wait_for_timeout(120)
        page.locator('.day-tile[data-day="1"]').click()
        page.wait_for_timeout(120)
        page.locator('[data-act="day-tab"][data-tab="quiz"]').last.click()
        page.wait_for_timeout(150)
        q1 = DATA[0]["q"][0]
        wrong_i = (q1["a"] + 1) % 4
        page.locator(f'.opt[data-i="{wrong_i}"]').click()
        page.wait_for_timeout(150)
        fb = page.inner_text("#fb")
        ok("q1 wrong fb", "오답" in fb and q1["o"][q1["a"]] in fb and "한 줄 팁" in fb, fb[:200])
        st = state(page)
        ok("q1 wrong stored (word+question)", st and st["wrong"] == ["d01_%d" % (q1["wi"] + 1)] and st["wq"] == ["d01_1"], st)
        page.screenshot(path=os.path.join(SHOTS, "04_day01_quiz_wrong_390.png"), full_page=True)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(120)

        q2 = DATA[0]["q"][1]
        page.locator(f'.opt[data-i="{q2["a"]}"]').click()
        page.wait_for_timeout(120)
        ok("q2 ok fb", "정답" in page.inner_text("#fb") and "정확해요" in page.inner_text("#fb"))
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(120)

        q3 = DATA[0]["q"][2]
        ok("q3 is ox", page.locator(".ox-btn").count() == 2)
        page.locator(f'.ox-btn[data-i="{q3["a"]}"]').click()
        page.wait_for_timeout(120)
        ok("q3 ok fb", "정확해요" in page.inner_text("#fb"))
        page.screenshot(path=os.path.join(SHOTS, "05_day01_ox_fb_390.png"), full_page=True)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(200)
        res = page.inner_text(".result")
        ok("result shown", "Day 01 완료!" in res and "2" in res and "/ 3" in res, res[:160])
        ok("done stored", state(page)["done"] == [1])
        page.screenshot(path=os.path.join(SHOTS, "06_day01_result_390.png"), full_page=True)

        # ---- 4. 새로고침 후 진도 유지 + 홈 CTA ----
        page.goto(url, wait_until="networkidle")
        add_fonts(page)
        page.wait_for_timeout(200)
        ok("persist ring 1/60", "1/60" in page.inner_text(".hero-ring").replace("\n", ""))
        ok("persist badge", page.inner_text("#note-badge") == "1", page.inner_text("#note-badge"))
        ok("tile done", "done" in (page.locator('.day-tile[data-day="1"]').get_attribute("class") or ""))
        ok("home wrong cta (1문제)", page.locator('.home-wrong [data-act="wrong-quiz"]').count() == 1
           and "틀린 문제만 다시 풀기 (1문제)" in page.inner_text(".home-wrong"), page.inner_text(".home-wrong") if page.locator(".home-wrong").count() else "")

        # ---- 5. Day 2: 1·2번 오답, 3번 정답 → 틀린 문제 3개 ----
        page.locator('.day-tile[data-day="2"]').click()
        page.wait_for_timeout(120)
        page.locator('[data-act="day-tab"][data-tab="quiz"]').last.click()
        page.wait_for_timeout(120)
        d2 = DATA[1]["q"]
        page.locator(f'.opt[data-i="{(d2[0]["a"] + 1) % 4}"]').click()
        page.wait_for_timeout(100)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(100)
        page.locator(f'.opt[data-i="{(d2[1]["a"] + 1) % 4}"]').click()
        page.wait_for_timeout(100)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(100)
        page.locator(f'.ox-btn[data-i="{d2[2]["a"]}"]').click()
        page.wait_for_timeout(100)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(150)
        page.locator('.result [data-act="go-home"]').click()
        page.wait_for_timeout(150)
        st = state(page)
        ok("wq has 3", st and st["wq"] == ["d01_1", "d02_1", "d02_2"], st)
        ok("home wrong cta (3문제)", "틀린 문제만 다시 풀기 (3문제)" in page.inner_text(".home-wrong"), page.inner_text(".home-wrong"))
        page.screenshot(path=os.path.join(SHOTS, "07_home_with_wrong_cta_390.png"), full_page=True)

        # ---- 6. 틀린 문제만 다시 풀기 ----
        page.locator('.home-wrong [data-act="wrong-quiz"]').click()
        page.wait_for_timeout(200)
        wh = page.inner_text(".day-head")
        ok("wrong mode header", "틀린 문제 다시 풀기" in wh and "3문제" in wh, wh)
        ok("wrong mode q count", "문제 1 / 3" in page.inner_text(".q-count"), page.inner_text(".q-count"))
        ok("wrong mode has no seg", page.locator(".seg").count() == 0)
        page.screenshot(path=os.path.join(SHOTS, "08_wrong_quiz_390.png"), full_page=True)

        # 1번(d01_1) 정답 → 오답 목록에서 정리
        page.locator(f'.opt[data-i="{q1["a"]}"]').click()
        page.wait_for_timeout(150)
        fb = page.inner_text("#fb")
        ok("wrong-mode correct fb", "정확해요" in fb and "오답 목록에서 정리했어요" in fb, fb[:200])
        st = state(page)
        ok("wq reduced to 2", st["wq"] == ["d02_1", "d02_2"], st)
        ok("wrong word d01 removed", ("d01_%d" % (q1["wi"] + 1)) not in st["wrong"], st)
        page.screenshot(path=os.path.join(SHOTS, "09_wrong_quiz_correct_fb_390.png"), full_page=True)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(120)

        # 2번(d02_1): 또 틀리면 그대로 남는다
        page.locator(f'.opt[data-i="{(d2[0]["a"] + 1) % 4}"]').click()
        page.wait_for_timeout(150)
        ok("wrong-mode wrong fb", "오답" in page.inner_text("#fb"))
        st = state(page)
        ok("wq keeps d02_1", st["wq"] == ["d02_1", "d02_2"], st)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(120)

        # 3번(d02_2): 정답 → 정리
        page.locator(f'.opt[data-i="{d2[1]["a"]}"]').click()
        page.wait_for_timeout(150)
        ok("wrong-mode q3 cleared", "오답 목록에서 정리했어요" in page.inner_text("#fb"))
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(200)
        wres = page.inner_text(".result")
        ok("wrong result", "틀린 문제 2 / 3 맞혔어요" in wres and "아직 1문제가 남아 있어요" in wres, wres[:200])
        ok("wrong result retry btn", "틀린 문제 한 번 더 (1문제)" in wres, wres[:200])
        ok("wq now only d02_1", state(page)["wq"] == ["d02_1"], state(page))
        page.screenshot(path=os.path.join(SHOTS, "10_wrong_quiz_result_390.png"), full_page=True)

        # 한 번 더 → 마지막 1문제 정답 → 모두 정리
        page.locator('.result [data-act="wrong-quiz"]').click()
        page.wait_for_timeout(150)
        ok("wrong round2 1문제", "문제 1 / 1" in page.inner_text(".q-count"), page.inner_text(".q-count"))
        page.locator(f'.opt[data-i="{d2[0]["a"]}"]').click()
        page.wait_for_timeout(120)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(200)
        wres2 = page.inner_text(".result")
        ok("wrong round2 result", "틀린 문제 1 / 1 맞혔어요" in wres2 and "오답 노트를 깨끗이 비웠어요" in wres2, wres2[:200])
        st = state(page)
        ok("wrong+wq emptied", st["wrong"] == [] and st["wq"] == [], st)
        page.locator('.result [data-act="go-home"]').click()
        page.wait_for_timeout(150)
        ok("badge hidden after clear", page.evaluate("document.getElementById('note-badge').hidden") is True)
        ok("no wrong cta after clear", page.locator('[data-act="wrong-quiz"]').count() == 0)

        # ---- 7. Day 3: 오답 → 노트 확인 → Day 3 재풀이 정답 시 정리 ----
        page.locator('.day-tile[data-day="3"]').click()
        page.wait_for_timeout(100)
        page.locator('[data-act="day-tab"][data-tab="quiz"]').last.click()
        page.wait_for_timeout(100)
        d3 = DATA[2]["q"]
        page.locator(f'.opt[data-i="{(d3[0]["a"] + 1) % 4}"]').click()
        page.wait_for_timeout(100)
        page.locator('[data-act="go-home"]').first.click()
        page.wait_for_timeout(120)
        page.locator('[data-act="go-note"]').first.click()
        page.wait_for_timeout(150)
        note = page.inner_text(".note")
        ok("note has word", DATA[2]["words"][d3[0]["wi"]]["w"] in note, note[:200])
        ok("note cta", "틀린 문제만 다시 풀기 (1문제)" in note, note[:200])
        page.screenshot(path=os.path.join(SHOTS, "11_note_390.png"), full_page=True)
        page.locator('[data-act="go-home"]').first.click()
        page.wait_for_timeout(100)
        page.locator('.day-tile[data-day="3"]').click()
        page.wait_for_timeout(100)
        page.locator('[data-act="day-tab"][data-tab="quiz"]').last.click()
        page.wait_for_timeout(100)
        page.locator(f'.opt[data-i="{d3[0]["a"]}"]').click()
        page.wait_for_timeout(120)
        ok("re-solve clears wrong", "오답 목록에서 정리했어요" in page.inner_text("#fb"))
        st = state(page)
        ok("state cleared after re-solve", st["wrong"] == [] and st["wq"] == [], st)

        # ---- 8. 처음부터 다시 풀기 (확인 모달) ----
        page.evaluate(f"localStorage.setItem('{OTHER_KEY}', JSON.stringify({{done:[5]}}))")
        page.locator('[data-act="go-home"]').first.click()
        page.wait_for_timeout(150)
        before = state(page)
        ok("state exists before reset", before and before["done"] and before["learned"], before)
        page.locator(".btn-reset").click()
        page.wait_for_timeout(120)
        ok("modal opens", page.locator("#modal").is_visible() and "처음부터 다시 풀까요?" in page.inner_text("#modal"))
        ok("modal text", "모두 지워지고 0%부터 다시 시작해요" in page.inner_text("#modal"))
        page.screenshot(path=os.path.join(SHOTS, "12_reset_modal_390.png"), full_page=True)
        overflow(page, "modal 390", results)
        page.locator('#modal button[data-act="modal-cancel"]').click()
        page.wait_for_timeout(100)
        ok("cancel closes modal", not page.locator("#modal").is_visible())
        ok("cancel keeps state", state(page) == before)
        page.locator(".btn-reset").click()
        page.wait_for_timeout(80)
        page.keyboard.press("Escape")
        page.wait_for_timeout(80)
        ok("escape closes modal", not page.locator("#modal").is_visible())
        ok("escape keeps state", state(page) == before)
        page.locator(".btn-reset").click()
        page.wait_for_timeout(80)
        page.locator('#modal [data-act="modal-ok"]').click()
        page.wait_for_timeout(200)
        ok("confirm closes modal", not page.locator("#modal").is_visible())
        ok("state key removed", page.evaluate(f"localStorage.getItem('{STATE_KEY}')") is None)
        ok("other grade key untouched", page.evaluate(f"localStorage.getItem('{OTHER_KEY}')") is not None)
        ok("home back to 0/60", "0/60" in page.inner_text(".hero-ring").replace("\n", ""))
        ok("learned back to 0/300", "0/300" in page.inner_text(".hero-stats").replace("\n", ""))
        ok("badge hidden", page.evaluate("document.getElementById('note-badge').hidden") is True)
        ok("no wrong cta after reset", page.locator('[data-act="wrong-quiz"]').count() == 0)
        ok("tiles not done", page.locator(".day-tile.done").count() == 0)
        page.reload(wait_until="networkidle")
        add_fonts(page)
        page.wait_for_timeout(200)
        ok("reset persists after reload", "0/60" in page.inner_text(".hero-ring").replace("\n", ""))
        page.evaluate("localStorage.clear()")

        # ---- 9. 60일 × 3문항 전수: 정답만 눌러 완주 ----
        page.goto(url, wait_until="networkidle")
        add_fonts(page)
        page.wait_for_timeout(150)
        bad_days = []
        for d in DATA:
            n = d["day"]
            page.locator(f'.day-tile[data-day="{n}"]').click()
            page.wait_for_timeout(12)
            page.locator('[data-act="day-tab"][data-tab="quiz"]').last.click()
            page.wait_for_timeout(12)
            for qi, q in enumerate(d["q"]):
                sel = f'.opt[data-i="{q["a"]}"]' if q["k"] == "mc" else f'.ox-btn[data-i="{q["a"]}"]'
                page.locator(sel).click()
                page.wait_for_timeout(6)
                if "정확해요" not in page.inner_text("#fb"):
                    bad_days.append((n, qi, "fb not ok"))
                page.locator('[data-act="quiz-next"]').click()
                page.wait_for_timeout(6)
            if f"Day {n:02d} 완료!" not in page.inner_text(".result"):
                bad_days.append((n, "result"))
            page.locator('.result [data-act="go-home"]').click()
            page.wait_for_timeout(12)
        ok("all 180 answered correctly", not bad_days, bad_days[:8])
        st = state(page)
        ok("all 60 done", st and len(st["done"]) == 60, len(st["done"]) if st else None)
        ok("no wrong after perfect run", st and st["wrong"] == [] and st["wq"] == [], st and (st["wrong"], st["wq"]))
        ok("home 60/60", "60/60" in page.inner_text(".hero-ring").replace("\n", ""))
        ok("home /300", "/300" in page.inner_text(".hero-stats").replace("\n", ""), page.inner_text(".hero-stats"))
        page.screenshot(path=os.path.join(SHOTS, "13_home_complete_390.png"), full_page=True)

        # ---- 10. 가로 넘침 (390 / 320 / 820) ----
        page.evaluate("localStorage.clear()")
        page.goto(url, wait_until="networkidle")
        add_fonts(page)
        page.wait_for_timeout(150)
        for w in (390, 320, 820):
            page.set_viewport_size({"width": w, "height": 844})
            page.wait_for_timeout(100)
            overflow(page, f"home {w}", results)
            if w in (390, 320):
                page.screenshot(path=os.path.join(SHOTS, f"19_home_footer_{w}.png"), full_page=True)
            page.locator(".btn-reset").click()
            page.wait_for_timeout(120)
            overflow(page, f"modal {w}", results)
            if w == 320:
                page.screenshot(path=os.path.join(SHOTS, "14_modal_320.png"), full_page=False)
            page.locator('#modal button[data-act="modal-cancel"]').click()
            page.wait_for_timeout(80)
            page.locator('.day-tile[data-day="13"]').click()
            page.wait_for_timeout(120)
            overflow(page, f"card {w}", results)
            page.locator('[data-act="day-tab"][data-tab="quiz"]').last.click()
            page.wait_for_timeout(120)
            overflow(page, f"quiz {w}", results)
            page.locator('.opt[data-i="0"]').click()
            page.wait_for_timeout(120)
            overflow(page, f"feedback {w}", results)
            if w == 320:
                page.screenshot(path=os.path.join(SHOTS, "15_quiz_320.png"), full_page=True)
            if w == 820:
                page.screenshot(path=os.path.join(SHOTS, "16_quiz_820.png"), full_page=True)
            page.locator('[data-act="go-home"]').first.click()
            page.wait_for_timeout(120)
            page.locator('.home-wrong [data-act="wrong-quiz"]').click()
            page.wait_for_timeout(150)
            overflow(page, f"wrong-quiz {w}", results)
            page.locator('.opt[data-i="0"]').click()
            page.wait_for_timeout(120)
            overflow(page, f"wrong-feedback {w}", results)
            page.locator('[data-act="go-home"]').first.click()
            page.wait_for_timeout(120)
        page.set_viewport_size({"width": 390, "height": 844})

        # Day 3 O/X 피드백(두 줄: 흥겹다 + 들뜨다) 확인
        page.locator('.day-tile[data-day="3"]').click()
        page.wait_for_timeout(120)
        page.locator('[data-act="day-tab"][data-tab="quiz"]').last.click()
        page.wait_for_timeout(120)
        page.locator('.opt[data-i="0"]').click()
        page.wait_for_timeout(60)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(60)
        page.locator('.opt[data-i="0"]').click()
        page.wait_for_timeout(60)
        page.locator('[data-act="quiz-next"]').click()
        page.wait_for_timeout(60)
        page.locator('.ox-btn[data-i="0"]').click()
        page.wait_for_timeout(120)
        fb3 = page.inner_text("#fb")
        ok("day3 ox two-word fb", "흥겹다" in fb3 and "들뜨다" in fb3, fb3[:300])
        page.screenshot(path=os.path.join(SHOTS, "17_day03_ox_fb_390.png"), full_page=True)
        overflow(page, "day3 ox fb 390", results)

        # ---- 11. 크몽 승인 활성 상태: 390·320px에서 아랫줄 2버튼 나란히 표시·문구·href·줄넘침 0 ----
        for w in (390, 320):
            ctx2 = browser.new_context(viewport={"width": w, "height": 844}, device_scale_factor=2,
                                       locale="ko-KR", timezone_id="Asia/Seoul")
            page2 = ctx2.new_page()
            page2.on("console", lambda m: console_errors.append("kmong:" + m.text) if m.type == "error" else None)
            page2.on("pageerror", lambda e: page_errors.append("kmong:" + str(e)))
            page2.goto(url, wait_until="networkidle")
            add_fonts(page2)
            page2.wait_for_timeout(200)
            kd = page2.evaluate("""() => {
              const q = s => document.querySelector(s);
              const r = el => el.getBoundingClientRect();
              const lines = el => { const rg = document.createRange(); rg.selectNodeContents(el);
                const rects = [...rg.getClientRects()].filter(x => x.width > 0 && x.height > 0);
                const tops = []; rects.forEach(x => { if (!tops.some(t => Math.abs(t - x.top) < 2)) tops.push(x.top); }); return tops.length; };
              const blog = q('#blog-link'), v = q('#video-link'), k = q('#kmong-link');
              return {
                blog_href: blog.getAttribute('href'),
                video_text: v.innerText.trim(), video_href: v.getAttribute('href'),
                v_target: v.getAttribute('target'), v_rel: v.getAttribute('rel'),
                k_text: k.innerText.trim(), k_href: k.getAttribute('href'),
                k_target: k.getAttribute('target'), k_rel: k.getAttribute('rel'),
                k_hidden: k.hidden, k_disp: getComputedStyle(k).display,
                vb: {l: r(v).left, r: r(v).right, t: r(v).top, w: r(v).width, h: r(v).height},
                kb: {l: r(k).left, r: r(k).right, t: r(k).top, w: r(k).width, h: r(k).height},
                bb: {l: r(blog).left, r: r(blog).right, t: r(blog).top, w: r(blog).width},
                v_lines: lines(v), k_lines: lines(k),
                v_clip: v.scrollWidth > v.clientWidth + 1, k_clip: k.scrollWidth > k.clientWidth + 1,
                vw: window.innerWidth
              };
            }""")
            ok(f"kmong active {w}: 2 buttons side by side",
               kd["k_hidden"] is False and kd["k_disp"] != "none" and abs(kd["vb"]["t"] - kd["kb"]["t"]) < 1.5
               and kd["vb"]["r"] <= kd["kb"]["l"] + 0.6 and abs(kd["vb"]["w"] - kd["kb"]["w"]) < 1.5, kd)
            ok(f"kmong active {w}: labels & hrefs",
               kd["video_text"] == "▶ 영상 보기" and kd["video_href"] == VIDEO
               and kd["k_text"] == "🛒 PDF 교재 구매" and kd["k_href"] == KMONG
               and kd["blog_href"] == BLOG
               and kd["k_target"] == "_blank" and kd["k_rel"] == "noopener noreferrer"
               and kd["v_target"] == "_blank" and kd["v_rel"] == "noopener noreferrer", kd)
            ok(f"kmong active {w}: no clipping",
               not kd["v_clip"] and not kd["k_clip"]
               and kd["v_lines"] == 1 and kd["k_lines"] == 1
               and kd["vb"]["h"] <= 58 and kd["kb"]["h"] <= 58
               and kd["kb"]["r"] <= kd["vw"] + 0.6 and kd["vb"]["l"] >= -0.6, kd)
            ok(f"kmong active {w}: top banner full row width",
               abs(kd["bb"]["w"] - (kd["kb"]["r"] - kd["vb"]["l"])) < 1.5 and kd["bb"]["t"] < kd["vb"]["t"], kd["bb"])
            overflow(page2, f"kmong-active home {w}", results)
            page2.locator('#video-link').scroll_into_view_if_needed()
            page2.wait_for_timeout(100)
            page2.locator('#home-links').screenshot(path=os.path.join(SHOTS, f"21_home_kmong_links_{w}.png"))
            ctx2.close()

        browser.close()
    if httpd:
        httpd.shutdown()

    print()
    passed = sum(1 for _, c, _ in results if c)
    for name, c, detail in results:
        print(("PASS " if c else "FAIL ") + name, "" if c else str(detail)[:200])
    print(f"\n{passed}/{len(results)} passed · console errors={len(console_errors)} · page errors={len(page_errors)}")
    if console_errors:
        print("console:", console_errors[:5])
    if page_errors:
        print("pageerror:", page_errors[:5])
    return 0 if passed == len(results) and not console_errors and not page_errors else 1


if __name__ == "__main__":
    sys.exit(main())
