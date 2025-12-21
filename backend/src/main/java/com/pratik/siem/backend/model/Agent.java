package com.pratik.siem.backend.model;

import org.bson.types.ObjectId;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

import java.time.Instant;

@Document(collection = "agents")
public class Agent {

    @Id
    private ObjectId id;

    private String agentId;
    private String os;
    private String arch;
    private String status;
    private Instant lastSeen;

    public Agent(String agentId, String os, String arch) {
        this.agentId = agentId;
        this.os = os;
        this.arch = arch;
        this.status = "online";
        this.lastSeen = Instant.now();
    }

    public ObjectId getId() {
        return id;
    }

    public String getAgentId() {
        return agentId;
    }

    public void touch() {
        this.lastSeen = Instant.now();
        this.status = "online";
    }
}
