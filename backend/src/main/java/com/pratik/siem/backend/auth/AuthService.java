package com.pratik.siem.backend.auth;

import com.pratik.siem.backend.dto.SignupRequest;
import com.pratik.siem.backend.model.User;
import com.pratik.siem.backend.repo.UserRepository;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.stereotype.Service;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

@Service
public class AuthService {

    private final UserRepository userRepository;
    private final BCryptPasswordEncoder passwordEncoder =
            new BCryptPasswordEncoder();

    public AuthService(UserRepository userRepository) {
        this.userRepository = userRepository;
    }

    public void signup(SignupRequest request) {
        // #region agent log
        agentLog("H1", "signup-start", "{\"email\":\"" + safe(request.getEmail()) + "\"}");
        // #endregion
        try {
            boolean exists = userRepository.findByEmail(request.getEmail()).isPresent();
            // #region agent log
            agentLog("H1", "signup-foundExisting", "{\"email\":\"" + safe(request.getEmail()) + "\",\"exists\":" + exists + "}");
            // #endregion

            if (exists) {
                throw new IllegalStateException("User already exists");
            }

            String hash = passwordEncoder.encode(request.getPassword());
            User user = new User(request.getEmail(), hash);

            // #region agent log
            agentLog("H2", "signup-beforeSave", "{\"email\":\"" + safe(request.getEmail()) + "\"}");
            // #endregion

            userRepository.save(user);

            // #region agent log
            agentLog("H2", "signup-saved", "{\"email\":\"" + safe(request.getEmail()) + "\"}");
            // #endregion
        } catch (Exception e) {
            // #region agent log
            agentLog("H3", "signup-error", "{\"email\":\"" + safe(request.getEmail()) + "\",\"error\":\"" + safe(e.getClass().getSimpleName() + ":" + e.getMessage()) + "\"}");
            // #endregion
            throw e;
        }
    }

    private void agentLog(String hypothesisId, String message, String dataJson) {
        try {
            String entry = "{\"sessionId\":\"debug-session\",\"runId\":\"run1\",\"hypothesisId\":\"" + hypothesisId
                    + "\",\"location\":\"AuthService.signup\",\"message\":\"" + message
                    + "\",\"data\":" + dataJson + ",\"timestamp\":" + System.currentTimeMillis() + "}\n";
            Files.writeString(Path.of("/home/pratik/Desktop/SIEM/.cursor/debug.log"), entry,
                    StandardOpenOption.CREATE, StandardOpenOption.APPEND);
        } catch (Exception ignored) {
        }
    }

    private String safe(String val) {
        if (val == null) return "";
        return val.replace("\\", "\\\\").replace("\"", "\\\"");
    }
}
