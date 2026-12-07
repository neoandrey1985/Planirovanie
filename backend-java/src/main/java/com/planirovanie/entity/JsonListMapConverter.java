package com.planirovanie.entity;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

/** Persists a list of JSON objects (maps) as TEXT — used for wiki page links/history. */
@Converter
public class JsonListMapConverter implements AttributeConverter<List<Map<String, Object>>, String> {
    private static final ObjectMapper M = new ObjectMapper();
    private static final TypeReference<List<Map<String, Object>>> T = new TypeReference<>() {};

    @Override
    public String convertToDatabaseColumn(List<Map<String, Object>> v) {
        try {
            return v == null ? "[]" : M.writeValueAsString(v);
        } catch (Exception e) {
            return "[]";
        }
    }

    @Override
    public List<Map<String, Object>> convertToEntityAttribute(String s) {
        if (s == null || s.isBlank()) return new ArrayList<>();
        try {
            return M.readValue(s, T);
        } catch (Exception e) {
            return new ArrayList<>();
        }
    }
}
