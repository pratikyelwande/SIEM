package com.pratik.siem.backend.model;

import org.bson.types.ObjectId;
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "agent_interfaces")
public class AgentInterface {

    @Id
    private ObjectId id;

    private ObjectId agentId;
    private String name;
    private String ip;
    private String mac;

    public AgentInterface(ObjectId agentId,
                          String name,
                          String ip,
                          String mac) {
        this.agentId = agentId;
        this.name = name;
        this.ip = ip;
        this.mac = mac;
    }
}
