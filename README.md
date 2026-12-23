# 초6 핵심 어휘 60일 완성 · 복습 퀴즈

초등 6학년 핵심 어휘 60일(300개 항목 · 낱말 331개 + 틀린 표기 9개)을 복습하는 웹 퀴즈입니다.
하루 5낱말 플래시카드(뜻 · 예문 · 한자 힌트 · 비슷/반대 배지)와
4지선다 2문항 + O/X 1문항(총 180문항) 퀴즈, 오답 노트, 틀린 문제만 다시 풀기,
처음부터 다시 풀기(전체 초기화)를 담고 있습니다.

- 주소: https://chac99775-collab.github.io/sulsul-vocab-g6/
- 학습 기록은 브라우저 `localStorage`의 `sulsul_vocab_g6_state_v1` 키 하나에만 저장됩니다.
  (같은 github.io 주소에 다른 학년 페이지가 올라가도 기록이 섞이지 않습니다.)
- 만든 곳: 엄마표 학습 자료실 · 술술 풀리는 한자
- 빌드: `web_vocab_g6/build_web.py`가 `web_src.html` + `vocab_book_g6/book_data.py`로 `index.html`을 만듭니다.
- 홈 하단 링크는 2단 표준 레이아웃입니다. 윗줄 `📖 PDF 학습 자료실`은 `build_web.py`의 `BLOG_URL`(현재 https://blog.naver.com/narcoticsh), 아랫줄 `▶ 영상 보기`는 `VIDEO_URL`(현재 https://www.youtube.com/@sulsul_hanja)로 연결됩니다. `KMONG_URL`은 현재 빈 값이라 `🛒 PDF 교재 구매` 버튼이 숨겨져 있고, 크몽 승인 후 `KMONG_URL`에 상품 주소를 넣고 다시 빌드하면 아랫줄에 나란히 자동 표시됩니다.
