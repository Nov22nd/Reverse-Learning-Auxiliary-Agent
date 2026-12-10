package com.webagent.core.gate;

import com.webagent.core.Contracts;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * P5 预算 + P6 会话累积（同 session 被拒 &gt;= SESSION_REJECT_LIMIT 次冻结，ADR-001）。
 *
 * <p><b>修复记录（2026-12-10，F-01c）</b>：此前 {@link #allow} 里只有
 * {@code used.putIfAbsent(...)} 和 {@code return true;}，<b>从不检查预算上限</b>，
 * 是一个恒真桩 —— 即 ADR-001 P5 从未生效。现补全：
 * <ul>
 *   <li>会话冻结优先于一切；</li>
 *   <li>已用步数 + 本次请求预算 超过上限时拒绝（BUDGET_EXCEEDED 语义由调用方处理）；</li>
 *   <li>budget 越界由 PreGate 前置校验，本类只负责累计。</li>
 * </ul>
 */
public class Budget {

    /** 单会话累计预算上限（防跨请求无限刷预算，ADR-001 P5 的会话级补充）。 */
    public static final int SESSION_TOTAL_CAP = 5000;

    private final Map<String, Integer> used = new ConcurrentHashMap<>();      // session_id -> 已用步数
    private final Map<String, Integer> rejected = new ConcurrentHashMap<>();  // session_id -> 被拒次数

    /**
     * 是否允许本次请求。
     *
     * @param sessionId   会话标识
     * @param budget      本次请求的预算（已在 PreGate 校验 ∈[MIN,MAX]）
     * @param denyReason  拒绝时写入 reason_code 文本
     * @return true 允许；false 拒绝（原因写入 denyReason）
     */
    public boolean allow(String sessionId, int budget, StringBuilder denyReason) {
        if (rejected.getOrDefault(sessionId, 0) >= Contracts.SESSION_REJECT_LIMIT) {
            denyReason.append("SESSION_FROZEN");
            return false;
        }
        int already = used.getOrDefault(sessionId, 0);
        if (already + budget > SESSION_TOTAL_CAP) {
            denyReason.append("BUDGET_EXCEEDED");
            return false;
        }
        used.putIfAbsent(sessionId, already);
        return true;
    }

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

    /** 被拒次数（观测/测试用）。 */
    public int rejectedOf(String sessionId) {
        return rejected.getOrDefault(sessionId, 0);
    }
}
