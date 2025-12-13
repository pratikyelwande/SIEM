package com.pratik.siem.backend.config;

import io.github.cdimascio.dotenv.Dotenv;

public final class EnvConfig {

    private EnvConfig() {
        // utility class
    }

    static {
        Dotenv dotenv = Dotenv.configure()
                .ignoreIfMalformed()
                .ignoreIfMissing()
                .load();

        dotenv.entries().forEach(entry ->
                System.setProperty(entry.getKey(), entry.getValue())
        );
    }
}
