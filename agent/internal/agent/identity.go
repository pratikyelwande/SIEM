package agent

import (
	"os"
	"path/filepath"
	"strings"

	"github.com/google/uuid"
)

func GetOrCreateAgentID() (string, error) {
	home, err := os.UserHomeDir()
	if err != nil {
		return "", err
	}

	dir := filepath.Join(home, ".siem")
	path := filepath.Join(dir, "agent.id")

	if b, err := os.ReadFile(path); err == nil {
		return strings.TrimSpace(string(b)), nil
	}

	if err := os.MkdirAll(dir, 0700); err != nil {
		return "", err
	}

	id := uuid.NewString()

	if err := os.WriteFile(path, []byte(id), 0600); err != nil {
		return "", err
	}

	return id, nil
}
