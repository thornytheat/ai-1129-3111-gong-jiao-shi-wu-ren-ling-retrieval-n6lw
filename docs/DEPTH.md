# 业务模块与边界测试

领域 `AI/ML` · 子方向 `搜索与推荐`。

## 功能模块

| 编号 | 业务子包 | 职责 | 核心文件 | 测试 |
|---|---|---|---|---|
| M1 | claim_intake | 失物登记单约束与归一化 | `src/transitclaim/claim_intake/parsing.py` | `tests/test_claim_intake.py` |
| M2 | found_item_register | 按查询时间重建版本与隔离脏行 | `src/transitclaim/found_item_register/mapping.py` | `tests/test_found_item_register.py` |
| M3 | route_proximity | 关键词和业务结构多路检索 | `src/transitclaim/route_proximity/matching.py` | `tests/test_route_proximity.py` |
| M4 | custody_check | 业务硬约束与裁决理由 | `src/transitclaim/custody_check/rules.py` | `tests/test_custody_check.py` |
| M5 | claim_confidence | 业务价值重排和结果摘要 | `src/transitclaim/claim_confidence/scoring.py` | `tests/test_claim_confidence.py` |
| M6 | handover_journal | 批内守恒、基线对比与结果复核 | `src/transitclaim/handover_journal/metrics.py` | `tests/test_handover_journal.py` |
| M7 | index_serving | 重建期索引服役判定与补录叠加召回 | `src/transitclaim/index_serving/service.py` | `tests/test_index_serving.py` |

## 风险与验证

| 编号 | 业务风险 | 处理位置 | 测试 |
|---|---|---|---|
| TRAP-45 | 全角、组合字符使查询证据偏移 | `src/transitclaim/claim_intake/parsing.py` | `tests/test_claim_intake.py::test_original_offsets` |
| TRAP-42 | 未来版本污染索引 | `src/transitclaim/route_proximity/matching.py` | `tests/test_route_proximity.py::test_session_uses_historical_index` |
| TRAP-25 | 同一版本冲突时任取一条 | `src/transitclaim/found_item_register/mapping.py` | `tests/test_found_item_register.py::test_conflicting_revisions_are_isolated` |
| TRAP-23 | 生效窗口端点双算 | `src/transitclaim/found_item_register/mapping.py` | `tests/test_found_item_register.py::test_exact_effective_end_belongs_to_next_window` |
| TRAP-50 | 把关键词与业务原始得分直接相加 | `src/transitclaim/route_proximity/matching.py` | `tests/test_route_proximity.py::test_rank_fusion_is_scale_invariant` |
| TRAP-43 | 无正例单据评估除零 | `src/transitclaim/handover_journal/metrics.py` | `tests/test_handover_journal.py::test_empty_truth_kept_as_separate_slice` |
| TRAP-53 | 回放顺序改变单据得分 | `src/transitclaim/handover_journal/metrics.py` | `tests/test_handover_journal.py::test_batch_does_not_change_short_request` |
| TRAP-61 | 重建期间旧索引漏掉补录物品 | `src/transitclaim/index_serving/service.py` | `tests/test_index_serving.py::test_overlay_recalls_fresh_backfill_before_rebuild` |
| TRAP-62 | 撤回物品经旧索引词项进入候选 | `src/transitclaim/index_serving/index.py` | `tests/test_index_serving.py::test_withdrawn_item_never_enters_candidates_via_old_index` |
| TRAP-63 | 并发更新使召回排序跨版本混排 | `src/transitclaim/index_serving/source.py` | `tests/test_index_serving.py::test_concurrent_update_does_not_disturb_pinned_query` |
