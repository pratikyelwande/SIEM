package agent

type RegistrationPayload struct {
	AgentID    string          `json:"agent_id"`
	OS         string          `json:"os"`
	Arch       string          `json:"arch"`
	Interfaces []InterfaceInfo `json:"interfaces"`
	Timestamp  int64           `json:"timestamp"`
}
