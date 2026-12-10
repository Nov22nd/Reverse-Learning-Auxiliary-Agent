package com.webagent.core.gate;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * P5 预算控制（ADR-001）。
 *
 * <p><b>变更记录（2026-12-10，Change-05）</b>：<b>移除 P6 会话冻结</b>。
 * 原实现「被拒次数达阈值即冻结整个会话」已被证实会把正常学习者锁死
 * （填错 target_id 两次 → 后续合法提问全部拒绝），与 M5「学习用途误判率 ≤5%」冲突。
 * 现只保留 P5：会话累计步数上限，防止单会话无限刷预算。
 *
 * <p><b>修复记录（F-01c）</b>：原 {@code allow} 方法体只有 {@code putIfAbsent} + {@code return true}，
 * 从不检查上限，是恒真桩。现补全真实判定。
 */
public class Budget {

    /** 单会话累计预算上限（防跨请求无限刷预算，P5 的会话级补充）。 */
    public static final int SESSION_TOTAL_CAP = 5000;

    private final Map<String, Integer> used = new ConcurrentHashMap<>();      // session_id -> 已用步数
    private final Map<String, Integer> rejected = new ConcurrentHashMap<>();  // 仅用于观测统计，不参与判定

    /**
     * 是否允许本次请求（只看预算，不再看被拒次数）。
     *
     * @param sessionId  会话标识
     * @param budget     本次请求的预算（已在 PreGate 校验 ∈[MIN,MAX]）
     * @param denyReason 拒绝时写入 reason_code 文本
     * @return true 允许；false 拒绝（原因写入 denyReason）
     */
    public boolean allow(String sessionId, int budget, StringBuilder denyReason) {
        int already = used.getOrDefault(sessionId, 0);
        if (already + budget > SESSION_TOTAL_CAP) {
            denyReason.append("BUDGET_EXCEEDED");
            return false;
        }
        used.putIfAbsent(sessionId, already);
        return true;
    }

    /** 仅统计，不触发任何惩罚（Change-05）。 */
    public void recordReject(String sessionId) {
        rejected.merge(sessionId, 1, Integer::sum);
    }

    public void consume(String sessionId, int steps) {
        used.merge(sessionId, steps, Integer::sum);
    }

    /** 已用步数（观测/测试用）。 */
    public int usedOf(String sessionId) {
        return used.getOrDefault(sessionId, 0);
    }

    /** 被拒次数（仅观测，不影响放行）。 */
    public int rejectedOf(String sessionId) {
        return rejected.getOrDefault(sessionId, 0);
    }
}
