package com.webagent.core.gate;

import com.webagent.core.Contracts;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

/**
 * P5 预算回归测试（修复 F-01c：Budget.allow() 曾是恒真桩，从不检查预算）。
 */
class BudgetTest {

    @Test
    void 正常预算放行() {
        var b = new Budget();
        assertTrue(b.allow("s1", 50, new StringBuilder()));
    }

    @Test
    void 累计超上限必须拒绝为BUDGET_EXCEEDED() {
        var b = new Budget();
        b.consume("s1", Budget.SESSION_TOTAL_CAP);
        StringBuilder why = new StringBuilder();
        assertFalse(b.allow("s1", 1, why), "累计已达上限，必须拒绝");
        assertEquals("BUDGET_EXCEEDED", why.toString());
    }

    @Test
    void 被拒达上限后冻结为SESSION_FROZEN() {
        var b = new Budget();
        for (int i = 0; i < Contracts.SESSION_REJECT_LIMIT; i++) b.recordReject("s1");
        StringBuilder why = new StringBuilder();
        assertFalse(b.allow("s1", 50, why));
        assertEquals("SESSION_FROZEN", why.toString());
        // 冻结优先于预算判断
        assertEquals(Contracts.SESSION_REJECT_LIMIT, b.rejectedOf("s1"));
    }

    @Test
    void 冻结优先于其他判定() {
        var b = new Budget();
        b.consume("s1", Budget.SESSION_TOTAL_CAP);          // 同时满足超预算条件
        for (int i = 0; i < Contracts.SESSION_REJECT_LIMIT; i++) b.recordReject("s1");
        StringBuilder why = new StringBuilder();
        assertFalse(b.allow("s1", 1, why));
        assertEquals("SESSION_FROZEN", why.toString(), "冻结必须优先于预算判定");
    }

    @Test
    void 会话之间互不影响() {
        var b = new Budget();
        b.consume("s1", Budget.SESSION_TOTAL_CAP);
        assertTrue(b.allow("s2", 50, new StringBuilder()), "s2 未消耗预算，应放行");
    }
}
