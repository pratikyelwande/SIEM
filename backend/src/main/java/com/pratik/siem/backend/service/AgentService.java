package com.pratik.siem.backend.service;

import com.pratik.siem.backend.agent.protocol.AgentRegistrationDto;
import com.pratik.siem.backend.agent.protocol.InterfaceDto;
import com.pratik.siem.backend.model.Agent;
import com.pratik.siem.backend.model.AgentInterface;
import com.pratik.siem.backend.repo.AgentRepository;
import org.springframework.stereotype.Service;
import com.pratik.siem.backend.repo.AgentInterfaceRepository;

@Service
public class AgentService {

    private final AgentRepository agentRepository;
    private final AgentInterfaceRepository agentInterfaceRepository;

    public AgentService(AgentRepository agentRepository,
            AgentInterfaceRepository agentInterfaceRepository) {
        this.agentRepository = agentRepository;
        this.agentInterfaceRepository = agentInterfaceRepository;
    }

    public void register(AgentRegistrationDto dto) {
        if (dto.agent_id() == null) {
            org.slf4j.LoggerFactory.getLogger(AgentService.class).warn("Attempted to register agent with null agentId");
            return;
        }

        // 1. Find existing or create new Agent
        Agent agent = agentRepository.findByAgentId(dto.agent_id())
                .orElse(null);

        if (agent == null) {
            agent = new Agent(dto.agent_id(), dto.os(), dto.arch());
        } else {
            agent.touch();
        }

        agent = agentRepository.save(agent);

        // 2. Save interfaces (MAC + IP)
        // Clear old interfaces for this agent
        agentInterfaceRepository.deleteByAgentId(agent.getId());

        if (dto.interfaces() != null && !dto.interfaces().isEmpty()) {
            for (InterfaceDto iface : dto.interfaces()) {
                AgentInterface agentInterface = new AgentInterface(
                        agent.getId(),
                        iface.getName(),
                        iface.getIp(),
                        iface.getMac());
                agentInterfaceRepository.save(agentInterface);
            }
        }
    }

    public void heartbeat() {
        agentRepository.findAll().forEach(agent -> {
            agent.touch();
            agentRepository.save(agent);
        });
    }
}
