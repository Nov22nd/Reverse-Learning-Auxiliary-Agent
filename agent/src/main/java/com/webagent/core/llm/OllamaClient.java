package com.webagent.core.llm;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

import java.time.Duration;
import java.util.List;
import java.util.Map;

/**
 * 本地 Ollama 通道（正式/离线可选，ADR-009）：宿主机 Ollama 守护进程。
 * 模型与参数见 design/ADR-003 选择记录（temperature=0.2，num_ctx&gt;=8192）。
 *
 * <p><b>修复记录（2026-12-10，F-02）</b>：此前 explain() 与 classify() 都只抛
 * {@code UnsupportedOperationException("TODO Phase 3/4")} —— 即 ADR-009 的"本地通道"
 * <b>从未实现</b>，而文档把它写成"正式可选通道"。现按 Ollama 原生 /api/chat 实现：
 * <ul>
 *   <li>num_ctx / temperature 走 options，与 ADR-003 一致；</li>
 *   <li>失败统一抛 {@link LlmUnavailableException}，由 Skill 收敛为 UNCERTAIN/TOOL_FAILURE；</li>
 *   <li>不向用户暴露堆栈（ADR-001 Q5 诚实路径）。</li>
 * </ul>
 */
@Component
@ConditionalOnProperty(name = "webagent.llm.channel", havingValue = "local-ollama")
public class OllamaClient implements LlmClient {

    private static final ObjectMapper M = new ObjectMapper();

    private final RestClient http;
    private final String model;
    private final int numCtx;
    private final double temperature;
    private final int timeoutSeconds;
    private final int retry;

    public OllamaClient(@Value("${webagent.llm.ollama.base-url:http://localhost:11434}") String baseUrl,
                        @Value("${webagent.llm.ollama.model:qwen2.5-coder:7b}") String model,
                        @Value("${webagent.llm.ollama.num-ctx:8192}") int numCtx,
                        @Value("${webagent.llm.ollama.temperature:0.2}") double temperature,
                        @Value("${webagent.llm.timeout-seconds:60}") int timeoutSeconds,
                        @Value("${webagent.llm.retry:1}") int retry) {
        this.model = model;
        this.numCtx = numCtx;
        this.temperature = temperature;
        this.timeoutSeconds = timeoutSeconds;
        this.retry = retry;
        // 用 JDK HttpClient 配超时（RestClient 的请求级超时在 6.1 以下不统一，这里显式给）
        var factory = new org.springframework.http.client.JdkClientHttpRequestFactory(
                java.net.http.HttpClient.newBuilder()
                        .connectTimeout(Duration.ofSeconds(Math.min(timeoutSeconds, 10)))
                        .build());
        factory.setReadTimeout(Duration.ofSeconds(timeoutSeconds));
        this.http = RestClient.builder().baseUrl(baseUrl).requestFactory(factory).build();
    }

    @Override
    public LlmResponse explain(String systemPrompt, String untrustedCodePayload) {
        return chat(systemPrompt, untrustedCodePayload, temperature);
    }

    /** LEARN_QA 兜底分类：输出限定 labels 之一；未命中返回 null 由 Router 回落。 */
    @Override
    public String classify(String query, String[] labels) {
        String sys = "你是意图分类器。只输出以下标签之一，不要任何其他文字：" + String.join("/", labels);
        String content = chat(sys, query, 0.0).content().trim();
        for (String l : labels) {
            if (content.contains(l)) return l;
        }
        return null;
    }

    private LlmResponse chat(String system, String user, double temp) {
        String body;
        try {
            body = M.writeValueAsString(Map.of(
                    "model", model,
                    "stream", false,
                    "messages", List.of(
                            Map.of("role", "system", "content", system == null ? "" : system),
                            Map.of("role", "user", "content", user == null ? "" : user)),
                    "options", Map.of(
                            "temperature", temp,
                            "num_ctx", numCtx)));
        } catch (Exception e) {
            throw new LlmUnavailableException("Ollama 请求序列化失败", e);
        }
        for (int attempt = 0; attempt <= retry; attempt++) {
            long t0 = System.currentTimeMillis();
            try {
                String resp = http.post().uri("/api/chat").body(body)
                        .retrieve().body(String.class);
                return parse(resp, System.currentTimeMillis() - t0);
            } catch (Exception e) {
                if (attempt == retry) {
                    throw new LlmUnavailableException(
                            "Ollama 调用失败（已重试 " + retry + " 次）: " + e.getMessage(), e);
                }
            }
        }
        throw new LlmUnavailableException("Ollama 不可达", null);
    }

    private LlmResponse parse(String resp, long latencyMs) {
        try {
            JsonNode root = M.readTree(resp);
            String content = root.path("message").path("content").asText("");
            int prompt = root.path("prompt_eval_count").asInt(0);
            int completion = root.path("eval_count").asInt(0);
            return new LlmResponse(content, prompt, completion, latencyMs);
        } catch (Exception e) {
            throw new LlmUnavailableException("Ollama 响应解析失败: " + e.getMessage(), e);
        }
    }
}
