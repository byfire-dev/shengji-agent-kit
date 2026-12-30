# 草稿数据格式

以下仅为结构示例，禁止照搬数据。

```json
{"version":2,"draft_version":0,"title":"访谈分析与追访提纲","refs":[12],"notes":[{"t":5.39,"title":"核实停机前动作"}],"corrections":[{"index":1,"name":"受访者","text":"经确认的本段文字"}],"text":"## 访谈发现\n受访者描述了当时的动作。[1@00:05.39]"}
```

version 为录音版本。首次 draft_version 为 0，更新时传原草稿版本并提交完整新稿。refs 第一项为 A，后续为同项目授权录音编号，按脚注编号排序。corrections 可为空数组，index 用逐字稿返回值，name 或 text 可分别省略。遇到 409 重新读取版本、核对变化，不盲目覆盖。无权限时说明受限环节。
