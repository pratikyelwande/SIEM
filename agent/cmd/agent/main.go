package main

import (
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"time"
)

type StartupInfo struct {
	OS   string `json:"os"`
	Arch string `json:"arch"`
	Pid  int    `json:"pid"`
}

func main() {
	info := StartupInfo{
		OS:   runtime.GOOS,
		Arch: runtime.GOARCH,
		Pid:  os.Getpid(),
	}

	b, _ := json.Marshal(info)
	fmt.Println(string(b))

	for {
		time.Sleep(10 * time.Second)
		fmt.Println(`{"heartbeat":true}`)
	}
}
