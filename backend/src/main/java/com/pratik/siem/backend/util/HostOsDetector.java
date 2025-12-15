package com.pratik.siem.backend.util;

public final class HostOsDetector {

    private HostOsDetector() {}

    public static HostOs detect() {
        String os = System.getProperty("os.name").toLowerCase();

        if (os.contains("win")) return HostOs.WINDOWS;
        if (os.contains("mac")) return HostOs.MAC;
        if (os.contains("nix") || os.contains("nux") || os.contains("aix")) {
            return HostOs.LINUX;
        }

        return HostOs.UNKNOWN;
    }

    public static String architecture() {
        return System.getProperty("os.arch");
    }
}
