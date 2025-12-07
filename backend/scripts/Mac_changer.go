package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"os/exec"
	"runtime"
)

type MacChangeRequest struct {
	SelectedInterface string `json:"selectedInterface"`
}

func main() {
	http.HandleFunc("/mac-changer", macChangerHandler)
	fmt.Println("✅ Go MAC changer server running on :8080")
	http.ListenAndServe(":8080", nil)
}

func macChangerHandler(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}

	var req MacChangeRequest
	err := json.NewDecoder(r.Body).Decode(&req)
	if err != nil || req.SelectedInterface == "" {
		http.Error(w, "Invalid request payload", http.StatusBadRequest)
		return
	}

	osType := runtime.GOOS
	fmt.Printf("🔍 Detected OS: %s, Interface: %s\n", osType, req.SelectedInterface)

	switch osType {
	case "linux":
		handleLinuxMACChange(w, req.SelectedInterface)
	case "windows":
		handleWindowsMACChange(w, req.SelectedInterface)
	default:
		http.Error(w, "Unsupported OS", http.StatusNotImplemented)
	}
}

func handleLinuxMACChange(w http.ResponseWriter, iface string) {
	// Verify interface exists
	if !interfaceExists(iface) {
		http.Error(w, "Network interface not found", http.StatusBadRequest)
		return
	}

	// Check macchanger installation
	if !isMacChangerInstalled() {
		if err := installMacChanger(); err != nil {
			http.Error(w, "macchanger installation failed: "+err.Error(), http.StatusInternalServerError)
			return
		}
	}

	// Bring interface down
	if output, err := runCommand("ip", "link", "set", "dev", iface, "down"); err != nil {
		http.Error(w, "Interface down failed: "+output, http.StatusInternalServerError)
		return
	}

	// Change MAC address
	output, err := runCommand("macchanger", "-r", iface)
	if err != nil {
		http.Error(w, "MAC change failed: "+output, http.StatusInternalServerError)
		return
	}

	// Bring interface up
	if output, err := runCommand("ip", "link", "set", "dev", iface, "up"); err != nil {
		http.Error(w, "Interface up failed: "+output, http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(map[string]string{
		"status":  "success",
		"message": "MAC address changed successfully",
		"output":  output,
	})
}

func handleWindowsMACChange(w http.ResponseWriter, iface string) {
	output, err := runCommand("powershell", "-Command",
		fmt.Sprintf(`Get-NetAdapter -Name "%s" | Set-NetAdapter -MacAddress (New-Object -ComObject Scriptlet.TypeLib).GUID.Substring(0,12) -Confirm:$false`, iface))

	if err != nil {
		http.Error(w, "Windows MAC change failed: "+output, http.StatusInternalServerError)
		return
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(map[string]string{
		"status":  "success",
		"message": "Windows MAC address changed successfully",
		"output":  output,
	})
}

// Helper functions
func runCommand(name string, arg ...string) (string, error) {
	cmd := exec.Command(name, arg...)
	output, err := cmd.CombinedOutput()
	return string(output), err
}

func isMacChangerInstalled() bool {
	_, err := exec.LookPath("macchanger")
	return err == nil
}

func installMacChanger() error {
	_, err := runCommand("apt-get", "install", "-y", "macchanger")
	return err
}

func interfaceExists(iface string) bool {
	_, err := os.Stat("/sys/class/net/" + iface)
	return !os.IsNotExist(err)
}
