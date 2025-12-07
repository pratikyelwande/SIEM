package main

import (
	"encoding/json"
	"fmt"
	"net"
	"os"
	"runtime"
)

type NetworkInterface struct {
	Name  string `json:"name"`
	MAC   string `json:"mac"`
	IP    string `json:"ip"`
	State string `json:"state"`
	OS    string `json:"os"`
}

func main() {
	// Step 1: Detect OS
	currentOS := runtime.GOOS

	// Step 2: Fetch network interfaces
	interfaces, err := net.Interfaces()
	if err != nil {
		fmt.Println("Error:", err)
		os.Exit(1)
	}

	var results []NetworkInterface

	for _, i := range interfaces {
		addrs, _ := i.Addrs()
		ip := ""
		for _, addr := range addrs {
			if ipnet, ok := addr.(*net.IPNet); ok && !ipnet.IP.IsLoopback() && ipnet.IP.To4() != nil {
				ip = ipnet.IP.String()
				break
			}
		}

		results = append(results, NetworkInterface{
			Name:  i.Name,
			MAC:   i.HardwareAddr.String(),
			IP:    ip,
			State: ifUp(i.Flags),
			OS:    currentOS,
		})
	}

	// Step 3: Print JSON output
	json.NewEncoder(os.Stdout).Encode(results)
}

func ifUp(flags net.Flags) string {
	if flags&net.FlagUp != 0 {
		return "up"
	}
	return "down"
}
