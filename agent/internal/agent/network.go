package agent

import (
	"net"
	"strings"
)

type InterfaceInfo struct {
	Name string `json:"name"`
	IP   string `json:"ip"`
	MAC  string `json:"mac"`
}

func isPhysicalNIC(name string) bool {
	deny := []string{
		"lo", "docker", "br-", "veth", "virbr",
		"vmnet", "cni", "flannel", "zt",
		"wg", "tun", "tap",
	}
	for _, d := range deny {
		if strings.HasPrefix(name, d) {
			return false
		}
	}
	return true
}

func CollectInterfaces() []InterfaceInfo {
	var out []InterfaceInfo

	ifaces, _ := net.Interfaces()
	for _, iface := range ifaces {

		if iface.Flags&net.FlagUp == 0 {
			continue
		}
		if iface.Flags&net.FlagLoopback != 0 {
			continue
		}
		if !isPhysicalNIC(iface.Name) {
			continue
		}
		if len(iface.HardwareAddr) == 0 {
			continue
		}

		addrs, _ := iface.Addrs()
		for _, a := range addrs {
			ipNet, ok := a.(*net.IPNet)
			if !ok {
				continue
			}
			ip := ipNet.IP.To4()
			if ip == nil {
				continue
			}

			out = append(out, InterfaceInfo{
				Name: iface.Name,
				IP:   ip.String(),
				MAC:  iface.HardwareAddr.String(),
			})
			break
		}
	}
	return out
}
