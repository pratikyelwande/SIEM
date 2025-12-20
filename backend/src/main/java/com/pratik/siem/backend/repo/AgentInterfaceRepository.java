package com.pratik.siem.backend.repo;

import com.pratik.siem.backend.model.AgentInterface;
import org.bson.types.ObjectId;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.stereotype.Repository;

@Repository
public interface AgentInterfaceRepository
                extends MongoRepository<AgentInterface, ObjectId> {

        void deleteByAgentId(ObjectId agentId);
}
