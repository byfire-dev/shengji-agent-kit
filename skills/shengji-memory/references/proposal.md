# 录音记忆契约 1

下例全为合成数据。用真实响应替换 P、编号、版本和时间。通过标准输入传 JSON。

`shengji memory run start --project P --file -`

```json
{"question":"Q901","base_version":0,"sources":[{"asset_id":71,"version":3}]}
```

新问题 base_version 为 0，否则用最新版本。run status --project P --id R 查询。run context --project P --id R --offset 0 读取带录音编号的 turns，t 单位秒。按 next 翻页，不允许混合版本。

`shengji memory proposal validate --project P --file -` 成功后，使用 `shengji memory proposal submit --project P --key sample-replay-01 --file -` 提交相同内容。每份新提案使用独立随机键，不能包含业务信息。

```json
{
  "schema":"memory.proposal/1","run_id":11,"action":"create",
  "title":"试用后是否更改配置？",
  "view":"样机测试保留了原面板，量产配置未知。",
  "reason":"首次获得操作员的试用反馈。",
  "limits":"仅一名操作员的自述，无采购记录。",
  "next_question":"定型时用了什么面板？",
  "evidence":[
    {"asset_id":71,"version":3,"start_ms":32000,"end_ms":40500,
     "type":"reported","statement":"操作员说样机仍使用原面板。",
     "case":"C901","case_title":"样机试用"}
  ]
}
```

每次 1–8 个录音版本、1–40 条证据。每条都须位于录音内且覆盖真实转写片段。类型 reported、opinion、observed、inference。case 和 case_title 可同时省略。问题编号 Q 加 1–12 位数字，案例编号 C 同理。同一案例标题应一致，先用 memory cases 核对。

action 选 create 新建、update 补充、narrow 限定、keep 仅补证据、correct 纠正。既有问题沿用标题。keep 逐字沿用 view。correct 必须重新提供自足证据，说明被纠正的内容。退回后重建 run 并重新提交。查 `shengji memory proposal show --project P --id N` 获取最新状态。
