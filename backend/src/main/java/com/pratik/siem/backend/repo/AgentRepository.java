package com.pratik.siem.backend.repo;

import com.pratik.siem.backend.model.Agent;
import org.bson.types.ObjectId;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface AgentRepository
                extends MongoRepository<Agent, ObjectId> {

        java.util.Optional<Agent> findByAgentId(String agentId);
}
