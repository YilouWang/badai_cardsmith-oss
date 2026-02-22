# Quality Rules

This file defines hard quality constraints and scoring guidance for Badai slides.

## Hard Rules

- Title position: page title must stay fixed in top header area, and never overlap body content.
- Header spacing: body top margin must adapt to title line count. No "too tight" or "too far" header-body gaps.
- Font floor: visible text should be >= 24px; preferred body size >= 30px.
- Visual hierarchy: main title uses neutral text color; section subtitles and key labels use accent color.
- Highlight usage: each page should have meaningful emphasis, but avoid over-highlighting.
- Overflow: no text or blocks should cross canvas bounds.
- Icon reliability: prefer transparent SVG or embedded data URI for local icons; avoid brittle `file://` loading paths.
- Template fit: use top-vs-bottom comparison layout when side-by-side layout would force excessive wrapping.

## Score Rubric

- 90-100: publish-ready, no critical layout issues.
- 80-89: minor readability/layout issues, still acceptable.
- 70-79: obvious issues, requires edits before publish.
- <70: major layout/readability failures.

## Auto Learn Updates

This section is auto-appended from user feedback during `badai report`.


- [2026-02-09 22:05] [十倍生产力] 主标题固定在顶部，正文不得随内容块漂移。
- [2026-02-09 22:05] [十倍生产力] 本地图标优先使用透明SVG或嵌入式data URI，避免路径加载失败。
- [2026-02-09 22:05] [十倍生产力] 对比页按文本密度自动切换左右/上下布局，避免单字换行。
- [2026-02-09 22:05] [十倍生产力] 主标题与副标题颜色分层：主标题中性，副标题和强调位使用accent。
