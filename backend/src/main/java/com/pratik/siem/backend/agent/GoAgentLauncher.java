package com.pratik.siem.backend.agent;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.pratik.siem.backend.agent.protocol.AgentRegistrationDto;
import com.pratik.siem.backend.service.AgentService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.file.Path;

@Component
public class GoAgentLauncher {

    private static final Logger log = LoggerFactory.getLogger(GoAgentLauncher.class);

    private final AgentService agentService;
    private final ObjectMapper objectMapper;

    public GoAgentLauncher(AgentService agentService,
            ObjectMapper objectMapper) {
        this.agentService = agentService;
        this.objectMapper = objectMapper;
    }

    public Process start(Path agentPath) {
        try {
            Process process = new ProcessBuilder(agentPath.toString())
                    .redirectErrorStream(true)
                    .start();

            new Thread(() -> readStdout(process),
                    "agent-stdout-reader").start();

            return process;

        } catch (Exception e) {
            throw new RuntimeException("Failed to start Go agent", e);
        }
    }

    private void readStdout(Process process) {
        try (BufferedReader r = new BufferedReader(
                new InputStreamReader(process.getInputStream()))) {

            String line;
            boolean registered = false;

            while ((line = r.readLine()) != null) {
                log.info("[AGENT] {}", line);

                if (!registered) {
                    AgentRegistrationDto dto = objectMapper.readValue(line, AgentRegistrationDto.class);

                    if (dto.agent_id() == null) {
                        continue;
                    }

                    agentService.register(dto);
                    registered = true;
                    continue;
                }

                if (line.contains("\"heartbeat\"")) {
                    agentService.heartbeat();
                }
            }
        } catch (Exception e) {
            log.error("Error reading agent output", e);
        }
    }
}
