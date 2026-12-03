# A1-V8 检查记录

## V8 复评相关回归

- 新增独立评分器元数据测试：7项V8专项测试全部通过。
- V7/V8 Retrieval 子集在新增独立评分器元数据专项测试前为 43 passed、2 skipped。加入该测试后为 44 passed、2 skipped。
- 推理源文件恢复到预测前冻结 SHA-256；99条输入、9876候选对、V7排名、Adapter和预测SHA核验通过。
- 评分器只在prediction freeze有效后读取Gold/证据标签；V7 Base 复现Recall@5 68.01%、Candidate Oracle@5 93.43%。

## 全量回归及基线

- 加入独立评分器测试前的第一次无夹具全量：283 passed、4 skipped、15 failed、13 errors；V8工作树缺少历史本地数据。
- V7基线工作树：275 passed、3 skipped、0 failed、0 errors。两边uv.lock SHA一致，均使用WSL CPython 3.12.14。
- 使用临时只读symlink复用V7的行情和Development夹具后，V8全量：298 passed、5 skipped、12 failed、0 errors。测试后symlink已移除。
- 13个A3 setup errors由V8缺少data/yahoo-2024-v1/manifest.json触发，复用夹具后消失。剩余12项：
  - 1项B1合并测试缺少data/financial-evidence-dev-003/source_manifest.json；
  - 9项Counterfactual配置/生成测试缺少本地Embedding tokenizer data/local-models/models/ea104dacec62c0de699686887e3f920caeb4f3e3/tokenizer.json；
  - 2项Counterfactual Runner测试因Development数据通过symlink解析到仓库外，被路径隔离检查拒绝。
- V7的全量基线没有复现这些失败，但V7本地夹具齐全且收集到的测试集合不同，不能将所有失败称为历史问题。未复制、下载或生成缺失数据，未修改测试断言。全量回归未通过。
- V8新增Replay/Scorer相关回归未发现失败。

## 训练、泄漏和资源

- Pilot正式训练1 epoch、50 optimizer steps、200 Train queries、600 pairs；冻结Base、LoRA更新、checkpoint恢复通过。
- 公开评测复用V7候选和排名，未重跑检索。99/99预测冻结后才读取Gold；GLM请求/Token为0。
- 训练峰值约2.64 GB allocated / 2.89 GB reserved。评测使用batch 1、未merge；batch 2及merge预检不满足等价条件。
- 正式推理未采集GPU利用率曲线和峰值显存。13.52/13.09/16.20秒是reranker forward mean/P50/P95，不含tokenizer/检索/上下文装配。

历史V7/V8检索、数据审计与负例挖掘结果保留。

归档阶段仅复核既有诊断。未额外加载测试数据，未打开 Private Gold 或金融决策 Holdout。
