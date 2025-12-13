package com.pratik.siem.backend.config;

import com.pratik.siem.backend.agent.GoAgentLauncher;
import com.pratik.siem.backend.util.HostOs;
import com.pratik.siem.backend.util.HostOsDetector;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import org.springframework.context.annotation.Configuration;

@Configuration
public class AgentBootstrap {

    private static Process AGENT_PROCESS;
    private static HostOs HOST_OS;

    @PostConstruct
    public void start() {
        HOST_OS = HostOsDetector.detect();

        if (HOST_OS == HostOs.UNKNOWN) {
            throw new IllegalStateException("Unsupported host OS");
        }

        System.out.println(
                "Detected OS: " + HOST_OS +
                        " (" + HostOsDetector.architecture() + ")"
        );

        AGENT_PROCESS = GoAgentLauncher.start(HOST_OS);
    }

    @PreDestroy
    public void stop() {
        if (AGENT_PROCESS != null) {
            AGENT_PROCESS.destroy();
            System.out.println("Go agent stopped");
        }
    }
}
