package main

import (
	"encoding/json"
	"fmt"
	"runtime"
	"time"

	"agent/internal/agent"
)

func main() {

	agentID, err := agent.GetOrCreateAgentID()
	if err != nil {
		panic(err)
	}

	payload := agent.RegistrationPayload{
		AgentID:    agentID,
		OS:         runtime.GOOS,
		Arch:       runtime.GOARCH,
		Interfaces: agent.CollectInterfaces(),
		Timestamp:  time.Now().Unix(),
	}

	b, _ := json.Marshal(payload)
	fmt.Println(string(b))

	for {
		time.Sleep(10 * time.Second)
		fmt.Println(`{"heartbeat":true}`)
	}
}
