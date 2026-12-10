package com.webagent.core;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

/** 契约测试（O2）：状态机语义、reason_code 全集、置信度公式与阈值。 */
class ContractsTest {

    @Test
    void reasonCode_全集10个且不含SESSION_FROZEN() {
        // Change-05：P6 会话冻结已移除，SESSION_FROZEN 从枚举中删除，故为 10 个
        assertEquals(10, Contracts.ReasonCode.values().length);
        for (Contracts.ReasonCode r : Contracts.ReasonCode.values()) assertNotNull(r.name());
        assertThrows(IllegalArgumentException.class,
                () -> Contracts.ReasonCode.valueOf("SESSION_FROZEN"),
                "Change-05：SESSION_FROZEN 必须已从枚举移除");
    }

    @Test
    void 状态机_七个状态() {
        assertEquals(7, Contracts.Status.values().length);
    }

    @Test
    void 置信度_公式与阈值() {
        // 0.4*1.0 + 0.3*1.0 + 0.2*1.0 + 0.1*1.0 = 1.0 -> CONFIRMED（>=0.75）
        var full = new Contracts.ConfidenceBreakdown(1.0, 1.0, 1.0, 1.0);
        assertEquals(1.0, full.value());
        // 0.4*1 + 0.3*0.2 + 0.2*1 + 0.1*1 = 0.76 -> 仍 CONFIRMED
        var mid = new Contracts.ConfidenceBreakdown(1.0, 0.2, 1.0, 1.0);
        assertTrue(mid.value() >= 0.75);
        // 0.4*0.5 + 0.3*0.2 + 0.2*0.5 + 0.1*1 = 0.5 -> UNCERTAIN
        var low = new Contracts.ConfidenceBreakdown(0.5, 0.2, 0.5, 1.0);
        assertTrue(low.value() < 0.75 && low.value() >= 0.40);
    }

    @Test
    void downgrade_降级为UNCERTAIN时必须标记复核() {
        var out = new Contracts.SkillOutput(Contracts.Status.CONFIRMED);
        out.downgrade(Contracts.Status.UNCERTAIN, Contracts.ReasonCode.EVIDENCE_FAILED);
        assertEquals(Contracts.Status.UNCERTAIN, out.getStatus());
        assertEquals(Contracts.ReasonCode.EVIDENCE_FAILED, out.getReasonCode());
        assertTrue(out.isReviewRequired(), "UNCERTAIN 必须 review_required（Q5 透传）");
    }
}
