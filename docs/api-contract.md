# API 契约（MVP）

后端默认地址：`http://127.0.0.1:8000`

## 1) 健康检查

- `GET /health`
- 响应：

```json
{"status": "ok"}
```

## 2) 搜索接口

- `POST /api/search`

请求体：

```json
{
  "query": "查找2020-2024年间关于相控阵雷达波束形成算法的学术论文",
  "mode": "full",
  "domain": "radar",
  "time_range": "5y",
  "source_types": [],
  "history": []
}
```

响应字段：

- `summary`: 字符串摘要
- `key_points`: 关键点数组
- `detailed_analysis`: 背景/方法/结果/结论
- `sources`: 来源列表（title/authors/year/url/relevance_score...）
- `related_topics`: 相关主题
- `follow_up_questions`: 建议追问
- `outline`: 大纲
- `mindmap_data`: Mermaid 文本
- `query_meta`: 领域识别、扩展词、参数提取、warnings、cache_hit
- `cost_meta`: token 估算

## 3) 搜索建议

- `GET /api/suggestions?q=关键词`
- 响应：

```json
{
  "suggestions": ["...", "..."]
}
```

## 4) 文件分析

- `POST /api/files/analyze`
- `multipart/form-data`，字段名 `file`

响应：

```json
{
  "file_name": "example.pdf",
  "file_type": ".pdf",
  "char_count": 12345,
  "summary": "...",
  "key_points": ["..."],
  "extracted_metrics": ["3.5 GHz", "12 dB"],
  "warnings": []
}
```
