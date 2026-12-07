package com.planirovanie.entity;

import com.fasterxml.jackson.annotation.JsonIgnore;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.persistence.*;

import java.util.List;
import java.util.Map;

/** Wiki page: Markdown body, optional tree parent, labels, links and version history. */
@Entity
@Table(name = "wiki_pages")
@JsonIgnoreProperties(ignoreUnknown = true)
public class WikiPage {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) @JsonIgnore public Long pk;
    @Column(name = "wp_id") @JsonProperty("id") public String wpId;
    @Column(name = "space_id") public String spaceId;
    @Column(name = "parent_id") public String parentId;
    public String title;
    public String slug;
    @Column(columnDefinition = "text") public String body;
    public String status;        // draft / published / archived
    @Convert(converter = ColsConverter.class)
    @Column(columnDefinition = "text")
    public List<String> labels;
    @Convert(converter = JsonListMapConverter.class)
    @Column(columnDefinition = "text")
    public List<Map<String, Object>> links;
    @Convert(converter = JsonListMapConverter.class)
    @Column(columnDefinition = "text")
    public List<Map<String, Object>> history;
    public String author;
    @Column(name = "updated_by") public String updatedBy;
    @Column(name = "updated_at") public String updatedAt;
    @JsonIgnore public Integer ord;
}
