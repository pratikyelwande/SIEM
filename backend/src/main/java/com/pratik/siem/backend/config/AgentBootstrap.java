package com.pratik.siem.backend.config;

import com.pratik.siem.backend.agent.GoAgentLauncher;
import com.pratik.siem.backend.util.HostOs;
import com.pratik.siem.backend.util.HostOsDetector;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

@Configuration
public class AgentBootstrap {

    private static final Logger log = LoggerFactory.getLogger(AgentBootstrap.class);

    private static Process AGENT_PROCESS;
    private static HostOs HOST_OS;

    private final Environment environment;

    public AgentBootstrap(Environment environment) {
        this.environment = environment;
    }

    @PostConstruct
    public void start() {

        // 1️⃣ Skip agent startup in dev profile
        if (Arrays.asList(environment.getActiveProfiles()).contains("dev")) {
            log.info("Dev profile active — skipping Go agent startup");
            return;
        }

        // 2️⃣ Detect OS
        HOST_OS = HostOsDetector.detect();
        if (HOST_OS == HostOs.UNKNOWN) {
            log.warn("Unsupported host OS detected — skipping Go agent startup");
            return;
        }

        String arch = HostOsDetector.architecture();
        log.info("Detected OS: {} ({})", HOST_OS, arch);

        // 3️⃣ Validate agent binary exists
        Path agentPath = Path.of("/app/agents", HOST_OS.name().toLowerCase(), "agent-" + HOST_OS.name().toLowerCase());

        if (!Files.exists(agentPath)) {
            log.warn("Go agent binary not found at {} — skipping agent startup", agentPath);
            return;
        }

        // 4️⃣ Start agent safely
        try {
            AGENT_PROCESS = GoAgentLauncher.start(HOST_OS);
            log.info("Go agent started successfully (pid={})", AGENT_PROCESS.pid());
        } catch (Exception e) {
            log.error("Failed to start Go agent — backend will continue without agent", e);
        }
    }

    @PreDestroy
    public void stop() {
        if (AGENT_PROCESS != null && AGENT_PROCESS.isAlive()) {
            AGENT_PROCESS.destroy();
            log.info("Go agent stopped");
        }
    }
}
