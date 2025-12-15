package com.pratik.siem.backend.agent;

import com.pratik.siem.backend.util.HostOs;

import java.io.BufferedReader;
import java.io.File;
import java.io.InputStreamReader;
import java.nio.file.Path;

public final class GoAgentLauncher {

    private GoAgentLauncher() {}

    public static Process start(HostOs os) {
        try {
            Path binary = switch (os) {
                case LINUX -> Path.of("agents/linux/agent-linux");
                case MAC -> Path.of("agents/mac/agent-mac");
                case WINDOWS -> Path.of("agents/windows/agent-windows.exe");
                default -> throw new IllegalStateException("Unsupported OS: " + os);
            };

            File file = binary.toFile();

            if (!file.exists()) {
                throw new IllegalStateException(
                        "Agent binary not found: " + file.getAbsolutePath()
                );
            }

            if (!file.canExecute()) {
                throw new IllegalStateException(
                        "Agent binary not executable: " + file.getAbsolutePath()
                );
            }

            ProcessBuilder pb = new ProcessBuilder(file.getAbsolutePath());
            pb.redirectErrorStream(true);

            Process process = pb.start();

            new Thread(() -> {
                try (BufferedReader r =
                             new BufferedReader(new InputStreamReader(process.getInputStream()))) {
                    String line;
                    while ((line = r.readLine()) != null) {
                        System.out.println("[AGENT] " + line);
                    }
                } catch (Exception e) {
                    e.printStackTrace();
                }
            }, "agent-stdout-reader").start();

            return process;

        } catch (Exception e) {
            throw new RuntimeException("Failed to start Go agent", e);
        }
    }
}
