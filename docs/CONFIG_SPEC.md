# Config 规范（精简版）

本项目使用 JSON 配置渲染图片。推荐在提交前运行：

```bash
badai validate config.user.json
```

Schema 路径：`schema/config.schema.json`

---

## 顶层字段

- `theme`：主题名（例如 `ai_event`，读取 `themes/*.json`）或自定义主题对象
- `badge`：徽标文案（可选）
- `watermark`：水印文案（可选）
- `series`：系列名（可选）
- `slides`：幻灯片数组（必填）
- `chromePath`：自定义 Chrome 路径（可选）
- `headless`：Puppeteer headless 模式（可选）
- `dumpio`：Puppeteer 日志（可选）
- `waitUntil`：渲染等待策略（可选，默认 `load`）
- `renderTimeout`：渲染超时（毫秒，可选，默认 60000）

---

## Slide 公共字段

- `type`：模板类型（必填）
- `pageNum`：页码显示（可选）
- `title` / `subtitle` / `text`：常用内容字段（可选）

模板类型与可用参数详见：`docs/TEMPLATES_PARAMS.md`

---

## 最小示例

```json
{
  "theme": "ai_event",
  "badge": "🐙 AI 大事件",
  "watermark": "🐙 八带",
  "series": "🐙 八带 AI 观察",
  "slides": [
    {
      "type": "cover.hero",
      "pageNum": "1/3",
      "title": "AI 帮你写 App",
      "subtitle": "不会编程也能做产品"
    },
    {
      "type": "text.block",
      "pageNum": "2/3",
      "title": "核心观点",
      "paragraphs": ["观点 1", "观点 2", "观点 3"]
    },
    {
      "type": "summary.cta",
      "pageNum": "3/3",
      "title": "一句话总结",
      "summary": "AI 是放大器",
      "cta": "关注八带，下篇见"
    }
  ]
}
```
