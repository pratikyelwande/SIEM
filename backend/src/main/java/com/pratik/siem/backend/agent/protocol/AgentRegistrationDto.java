// File: `backend/src/main/java/com/pratik/siem/backend/agent/protocol/AgentRegistrationDto.java`
package com.pratik.siem.backend.agent.protocol;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import java.util.List;

@JsonIgnoreProperties(ignoreUnknown = true)
public record AgentRegistrationDto(
        String agent_id,
        String os,
        String arch,
        List<InterfaceDto> interfaces,
        Long timestamp,
        Long pid
) {
    public AgentRegistrationDto {
        if (interfaces == null) {
            interfaces = List.of();
        }
        if (timestamp == null) {
            timestamp = 0L;
        }
        if (pid == null) {
            pid = 0L;
        }
    }
}