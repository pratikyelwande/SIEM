package com.pratik.siem.backend.auth;

import com.pratik.siem.backend.dto.SignupRequest;
import com.pratik.siem.backend.model.User;
import com.pratik.siem.backend.repo.UserRepository;
import com.pratik.siem.backend.security.JwtUtil;   // <-- ADD
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Service;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

@Service
public class AuthService {

    private final UserRepository userRepository;
    private final JwtUtil jwtUtil;                 // <-- ADD

    private final BCryptPasswordEncoder passwordEncoder =
            new BCryptPasswordEncoder();

    // 🔧 UPDATED CONSTRUCTOR (added JwtUtil)
    public AuthService(UserRepository userRepository,
                       JwtUtil jwtUtil) {
        this.userRepository = userRepository;
        this.jwtUtil = jwtUtil;
    }

    // ---------------- SIGNUP (UNCHANGED) ----------------

    public void signup(SignupRequest request) {
        agentLog("H1", "signup-start",
                "{\"email\":\"" + safe(request.getEmail()) + "\"}");

        try {
            boolean exists = userRepository.findByEmail(request.getEmail()).isPresent();

            agentLog("H1", "signup-foundExisting",
                    "{\"email\":\"" + safe(request.getEmail()) + "\",\"exists\":" + exists + "}");

            if (exists) {
                throw new IllegalStateException("User already exists");
            }

            String hash = passwordEncoder.encode(request.getPassword());
            User user = new User(request.getEmail(), hash);

            agentLog("H2", "signup-beforeSave",
                    "{\"email\":\"" + safe(request.getEmail()) + "\"}");

            userRepository.save(user);

            agentLog("H2", "signup-saved",
                    "{\"email\":\"" + safe(request.getEmail()) + "\"}");

        } catch (Exception e) {
            agentLog("H3", "signup-error",
                    "{\"email\":\"" + safe(request.getEmail())
                            + "\",\"error\":\""
                            + safe(e.getClass().getSimpleName() + ":" + e.getMessage()) + "\"}");
            throw e;
        }
    }

    // ---------------- LOGIN (UNCHANGED LOGIC) ----------------

    public String login(String email, String password) {

        User user = userRepository.findByEmail(email)
                .orElseThrow(() -> new IllegalArgumentException("Invalid credentials"));

        if (!passwordEncoder.matches(password, user.getPasswordHash())) {
            throw new IllegalArgumentException("Invalid credentials");
        }

        // This now compiles because jwtUtil EXISTS
        return jwtUtil.generateToken(user.getEmail());
    }

    // ---------------- HELPERS ----------------

    private void agentLog(String hypothesisId, String message, String dataJson) {
        try {
            String entry =
                    "{\"sessionId\":\"debug-session\""
                            + ",\"runId\":\"run1\""
                            + ",\"hypothesisId\":\"" + hypothesisId + "\""
                            + ",\"location\":\"AuthService\""
                            + ",\"message\":\"" + message + "\""
                            + ",\"data\":" + dataJson
                            + ",\"timestamp\":" + System.currentTimeMillis()
                            + "}\n";

            Files.writeString(
                    Path.of("/home/pratik/Desktop/SIEM/.cursor/debug.log"),
                    entry,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.APPEND
            );
        } catch (Exception ignored) {}
    }

    private String safe(String val) {
        if (val == null) return "";
        return val.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
