package com.pratik.siem.backend.config;

import com.pratik.siem.backend.agent.GoAgentLauncher;
import com.pratik.siem.backend.util.HostOs;
import com.pratik.siem.backend.util.HostOsDetector;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Configuration;

import java.nio.file.Files;
import java.nio.file.Path;

@Configuration
public class AgentBootstrap {

    private static final Logger log =
            LoggerFactory.getLogger(AgentBootstrap.class);

    private final GoAgentLauncher launcher;
    private final String linuxAgentPath;

    private Process agentProcess;

    public AgentBootstrap(
            GoAgentLauncher launcher,
            @Value("${siem.agent.linux:}") String linuxAgentPath
    ) {
        this.launcher = launcher;
        this.linuxAgentPath = linuxAgentPath;
    }

    @PostConstruct
    public void start() {

        if (linuxAgentPath == null || linuxAgentPath.isBlank()) {
            log.warn("Agent path not configured. Skipping agent startup.");
            return;
        }

        HostOs os = HostOsDetector.detect();
        if (os != HostOs.LINUX) {
            log.warn("Non-Linux OS detected. Skipping agent startup.");
            return;
        }

        Path agentPath = Path.of(linuxAgentPath).toAbsolutePath();
        log.info("Looking for Go agent at {}", agentPath);

        if (!Files.exists(agentPath)) {
            log.error("Go agent binary NOT FOUND at {}", agentPath);
            return;
        }

        agentProcess = launcher.start(agentPath);
        log.info("Go agent started (pid={})", agentProcess.pid());
    }

    @PreDestroy
    public void stop() {
        if (agentProcess != null && agentProcess.isAlive()) {
            agentProcess.destroy();
            log.info("Go agent stopped");
        }
    }
}
