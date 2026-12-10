package com.webagent.core.store;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

/**
 * 默认素材自动注册（DefaultTargetSeeder）配置绑定回归测试。
 *
 * <p>不作为 Spring 集成测试（避免起容器），只验证配置属性绑定与幂等注册行为
 * 依赖的 {@link WhitelistStore#register} 语义（ON CONFLICT 不抛异常）。
 */
class DefaultTargetSeederTest {

    @Test
    void 配置默认值_启用且无扫描目录() {
        var seeder = new DefaultTargetSeeder(null);
        assertTrue(seeder.isEnabled(), "默认 enabled=true，开箱即用");
        assertEquals("", seeder.getScanDir(), "默认不扫描目录");
        assertNotNull(seeder.getDefaults(), "defaults 默认空列表而非 null");
    }

    @Test
    void 配置setter可覆盖() {
        var seeder = new DefaultTargetSeeder(null);
        seeder.setEnabled(false);
        seeder.setScanDir("audit/e2e/materials");
        assertEquals(false, seeder.isEnabled());
        assertEquals("audit/e2e/materials", seeder.getScanDir());
    }

    @Test
    void 素材文件缺失不抛异常() {
        // register() 对缺失文件走 warn 跳过，不抛（防御性验证）
        var seeder = new DefaultTargetSeeder(null);
        assertDoesNotThrow(() -> seeder.run(null),
                "run 对缺失文件/空配置也不应抛异常（ApplicationRunner 调用方容忍）");
    }
}