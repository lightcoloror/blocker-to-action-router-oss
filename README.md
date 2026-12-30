# Blocker to Action Router

把一组模拟阻塞整理成待复核清单。每条只给出一个只读建议、一个人工确认问题或一个等待条件。程序只读取指定的 JSON 文件并打印预览。

## 运行

在仓库根目录用 Python 3.10 或更高版本执行。只依赖标准库。

```sh
python -B blocker_router.py packet --fixture fixtures/demo.json
python -B -m unittest discover -v
```

[输入示例](fixtures/demo.json)含五行。第 5 行与第 1 行重复，因此得到四条候选，每种分流各一条。`duplicates` 记录重复行和保留行的序号。预览始终给出 `mode = dry-run` 和 `dispatch_authorized = false`。

## 如何读结果

分流器按表格顺序判断，第一条满足的规则生效。

| 条件 | 分流 | 预览中唯一的建议字段 |
| --- | --- | --- |
| 优先级为 P0，或明确要求人工确认 | human | human_question |
| 下一步以“等待”“待回填”“待提供”或“待返回”起头 | waiting | waiting_for |
| 输入明确标记可只读核对 | ai | next_smallest_action |
| 其余情况 | external_dependency | waiting_for |

比如第 2 行即使允许只读核对，也会因 P0 生成“是否确认采用第二版的验收条件？”。调整第 5 行的优先级后重试，确认优先级冲突的两行都保留下来。

每行必须且只能含 `description`、`priority`、`human_required`、`ai_read_only`、`next_step`。两段文字均限 1 至 240 个字符，优先级只能是 P0 至 P3，两个标志只接受 JSON 布尔值。去重时只归一化空白，五个字段都相同才合并。格式错误或重复键使程序以 2 退出。

标志由输入提供。程序不判断指令是否安全，也没有执行、发送、分配人员或写回功能。请仅用虚构的练习数据，输出会包含输入文字。

## 许可

本项目采用 [MIT 许可证](LICENSE)。
