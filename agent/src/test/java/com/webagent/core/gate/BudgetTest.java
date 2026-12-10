package com.webagent.core.gate;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

/**
 * P5 预算测试。
 *
 * <p><b>Change-05 后</b>：P6 会话冻结已移除，本类只验证预算判定；
 * 另加一个"冻结确实已废弃"的断言，防止有人把 P6 偷偷加回来。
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
    void 被拒多次不再导致冻结_Change05() {
        // P6 冻结已移除：连续被拒 10 次后，正常请求仍必须放行
        var b = new Budget();
        for (int i = 0; i < 10; i++) b.recordReject("s1");
        StringBuilder why = new StringBuilder();
        assertTrue(b.allow("s1", 50, why),
                "Change-05：被拒次数不得影响放行（原 P6 会返回 SESSION_FROZEN）");
        assertEquals("", why.toString());
    }

    @Test
    void 被拒次数仅用于观测统计() {
        var b = new Budget();
        for (int i = 0; i < 3; i++) b.recordReject("s1");
        assertEquals(3, b.rejectedOf("s1"), "仍应统计，只是不参与判定");
    }

    @Test
    void 会话之间互不影响() {
        var b = new Budget();
        b.consume("s1", Budget.SESSION_TOTAL_CAP);
        assertTrue(b.allow("s2", 50, new StringBuilder()), "s2 未消耗预算，应放行");
    }
}
