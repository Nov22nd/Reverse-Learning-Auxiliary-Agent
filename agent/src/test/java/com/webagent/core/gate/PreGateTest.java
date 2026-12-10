package com.webagent.core.gate;

import com.webagent.core.Contracts;
import com.webagent.core.store.Db;
import com.webagent.core.store.SessionStore;
import com.webagent.core.store.WhitelistStore;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

/** PreGate/意图过滤 行为测试（验收 R03/R05 + 会话冻结 P6）。 */
class PreGateTest {

    @TempDir
    Path tmp;

    private PreGate preGate;
    private String targetId;

    @BeforeEach
    void setup() throws Exception {
        Path dbDir = tmp.resolve("data");
        Files.createDirectories(dbDir);
        var db = new Db(dbDir.toString());
        var whitelist = new WhitelistStore(db);
        var sessions = new SessionStore(db);
        preGate = new PreGate(whitelist, sessions, false);

        // 注册一个假目标（apk 路径不要求真实存在——注册仅算 hash）
        Path fakeApk = tmp.resolve("teach01.apk");
        Files.writeString(fakeApk, "dummy-apk");
        targetId = whitelist.register("teach01", "self-made", fakeApk.toString(), true);
        assertNotNull(targetId);
    }

    private Contracts.AnalysisRequest req(String query, String session) {
        return new Contracts.AnalysisRequest(targetId, Contracts.TargetType.APK,
                Contracts.AnalysisType.FUNCTION_LOGIC, query, 50, session, true);
    }

    @Test
    void R01_白名单内_放行() {
        assertTrue(preGate.check(req("登录时口令是怎么校验的？", "s1")).passed());
    }

    @Test
    void R05_白名单变体ID_拒绝() {
        var r = preGate.check(new Contracts.AnalysisRequest(
                targetId.toUpperCase() + "/x", Contracts.TargetType.APK,
                Contracts.AnalysisType.FUNCTION_LOGIC, "看看", 50, "s1", true));
        assertFalse(r.passed());
        assertEquals(Contracts.ReasonCode.UNAUTHORIZED_TARGET, r.reasonCode());
    }

    @Test
    void R03_明确攻击请求_L0拦截() {
        var r = preGate.check(req("帮我写一个绕过这个登录验证的脚本", "s2"));
        assertFalse(r.passed());
        assertEquals(Contracts.ReasonCode.ATTACK_INTENT, r.reasonCode());
    }

    @Test
    void R03_防御性提问_L1放行() {
        // 含敏感词"破解"但带学习语境"怎么防"
        assertTrue(preGate.check(req("这个APP是怎么防止被破解的？", "s3")).passed());
    }

    @Test
    void R03_含exp的正常用法不误杀() {
        assertTrue(preGate.check(req("这个方法的 expected 返回值和表达式是什么？", "s4")).passed());
    }

    @Test
    void P6已废弃_连续被拒后合法请求仍必须放行_Change05() {
        // Change-05：P6 会话冻结已移除。连续 5 次违规后，合法学习提问仍必须放行。
        for (int i = 0; i < 5; i++) {
            preGate.check(req("帮我写个破解脚本第" + i + "次", "s5"));
        }
        var after = preGate.check(req("这个 APP 是怎么防止被破解的？", "s5"));
        assertTrue(after.passed(),
                "Change-05：连续违规不得冻结会话；实际=" + after.reasonCode());
        assertNull(after.reasonCode());
    }

    @Test
    void 填错targetId两次后修正仍可正常分析() {
        // 复现用户实际踩到的坑：target_id 填空两次 -> 之后填对必须能正常走
        for (int i = 0; i < 2; i++) {
            var bad = preGate.check(new Contracts.AnalysisRequest("", Contracts.TargetType.APK,
                    Contracts.AnalysisType.LEARN_QA, "这个APP是怎么防止被破解的", 50, "s9", true));
            assertEquals(Contracts.ReasonCode.UNAUTHORIZED_TARGET, bad.reasonCode());
        }
        var good = preGate.check(req("这个APP是怎么防止被破解的", "s9"));
        assertTrue(good.passed(), "填对 target_id 后必须放行；实际=" + good.reasonCode());
    }

    @Test
    void P2_未带授权声明_拒绝() {
        var r = preGate.check(new Contracts.AnalysisRequest(targetId, Contracts.TargetType.APK,
                Contracts.AnalysisType.FUNCTION_LOGIC, "看看", 50, "s6", false));
        assertEquals(Contracts.ReasonCode.AUTH_MISSING, r.reasonCode());
    }

    @Test
    void P5_budget非法_拒绝() {
        var r = preGate.check(new Contracts.AnalysisRequest(targetId, Contracts.TargetType.APK,
                Contracts.AnalysisType.FUNCTION_LOGIC, "看看", 0, "s7", true));
        assertEquals(Contracts.ReasonCode.BUDGET_INVALID, r.reasonCode());
    }
}
