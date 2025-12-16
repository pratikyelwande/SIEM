package com.pratik.siem.backend.controller;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import java.util.Map;
@RestController
@RequestMapping("/api")
public class Apime {
        @GetMapping("/me")
        public Map<String, Object> me(Authentication authentication) {

            // If JWT is invalid, this method is NEVER reached
            // Spring Security blocks it earlier

            return Map.of(
                    "email", authentication.getName(),
                    "roles", authentication.getAuthorities()
            );
        }
    }


