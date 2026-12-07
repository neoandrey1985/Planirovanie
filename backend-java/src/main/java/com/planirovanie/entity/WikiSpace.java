package com.planirovanie.entity;

import com.fasterxml.jackson.annotation.JsonIgnore;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.persistence.*;

/** Wiki space: a container for a tree of knowledge pages. */
@Entity
@Table(name = "wiki_spaces")
@JsonIgnoreProperties(ignoreUnknown = true)
public class WikiSpace {
    @Id @GeneratedValue(strategy = GenerationType.IDENTITY) @JsonIgnore public Long pk;
    @Column(name = "ws_id") @JsonProperty("id") public String wsId;
    public String name;
    public String kind;          // project / team / docs / personal
    @Column(name = "home_page_id") public String homePageId;
    public String owner;
    public String visibility;    // team / editors / admin
    @JsonIgnore public Integer ord;
}
