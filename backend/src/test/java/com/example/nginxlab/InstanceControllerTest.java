package com.example.nginxlab;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;

class InstanceControllerTest {

    @Test
    void returnsConfiguredPortAndNginxForwardedClientIp() {
        InstanceController controller = new InstanceController(8081);
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/whoami");
        request.setRemoteAddr("172.30.250.10");
        request.addHeader("X-Real-IP", "172.30.250.50");
        request.addHeader("X-Forwarded-For", "172.30.250.50");
        request.addHeader("X-Forwarded-Proto", "https");

        Map<String, Object> result = controller.whoami(request);

        assertThat(result)
                .containsEntry("instancePort", 8081)
                .containsEntry("realClientIp", "172.30.250.50")
                .containsEntry("remoteAddr", "172.30.250.10")
                .containsEntry("xForwardedFor", "172.30.250.50")
                .containsEntry("xForwardedProto", "https")
                .containsEntry("requestUri", "/api/whoami");
        assertThat((String) result.get("observedAt")).isNotBlank();
    }

    @Test
    void directBackendAccessHasNoForwardedIp() {
        InstanceController controller = new InstanceController(8080);
        MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/whoami");
        request.setRemoteAddr("127.0.0.1");

        Map<String, Object> result = controller.whoami(request);

        assertThat(result.get("instancePort")).isEqualTo(8080);
        assertThat(result.get("realClientIp")).isNull();
        assertThat(result.get("remoteAddr")).isEqualTo("127.0.0.1");
    }

    @Test
    void healthIdentifiesPort() {
        assertThat(new InstanceController(8081).health())
                .containsEntry("status", "UP")
                .containsEntry("instancePort", 8081);
    }
}
