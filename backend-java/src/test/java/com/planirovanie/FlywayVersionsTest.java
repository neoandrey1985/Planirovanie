package com.planirovanie;

import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertTrue;

/** Two scripts with the same Flyway version stop the API before it listens, and nginx returns 502. */
class FlywayVersionsTest {

    private static final Pattern VERSION = Pattern.compile("^V(\\d+)__.*\\.sql$");

    @Test
    void migrationVersionsAreUnique() throws IOException {
        Path dir = Path.of("src/main/resources/db/migration");
        Set<String> seen = new HashSet<>();
        try (Stream<Path> files = Files.list(dir)) {
            files.filter(p -> p.getFileName().toString().endsWith(".sql")).forEach(p -> {
                String name = p.getFileName().toString();
                Matcher m = VERSION.matcher(name);
                assertTrue(m.matches(), "unexpected migration name: " + name);
                assertTrue(seen.add(m.group(1)), "duplicate Flyway version " + m.group(1) + " in " + name);
            });
        }
        assertTrue(seen.contains("14") && seen.contains("17"), seen.toString());
    }
}
