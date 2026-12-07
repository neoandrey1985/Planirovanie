package com.planirovanie.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.planirovanie.entity.*;
import java.util.List;

/** JSON transfer objects matching the front-end ST shape exactly. */
public final class Dtos {
    private Dtos() {}

    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class ParamsDto {
        public String name;
        public String start;
        public Integer sprintDays;
        public Double focus;
        public String today;
        public String goal;
        public Integer sprints;
        public String stageRoles;
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class BudgetDto {
        public Double rate;
        public Double total;
    }

    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class StateDto {
        public ParamsDto params;
        public List<Dod> dod;
        public List<DorItem> dorItems;
        public List<ScopeLog> scopeLog;
        public List<TeamMember> team;
        public List<Task> tasks;
        public List<Release> releases;
        public List<Milestone> milestones;
        @JsonProperty("techDebt") public List<TechDebt> techDebt;
        public List<Risk> risks;
        public List<Bug> bugs;
        public List<Holiday> calendar;
        public List<Retro> retro;
        public List<Mood> mood;
        public List<Skill> skills;
        public List<AgileMaturity> agile;
        public List<SprintGoal> sprintGoals;
        public List<Wsjf> wsjf;
        public List<Kudos> kudos;
        public List<Experiment> experiments;
        public List<RadarAxis> radar;
        public List<Rice> rice;
        public List<MoscowItem> moscow;
        public List<Faq> faq;
        public List<Grooming> grooming;
        public List<Demo> demo;
        public List<Daily> daily;
        public List<Vacation> vacation;
        public List<Birthday> birthdays;
        public List<Dependency> deps;
        public List<Okr> okr;
        public List<ChangeRequest> changeRequests;
        public List<Issue> issues;
        public List<Stakeholder> stakeholders;
        public List<Decision> decisions;
        public List<Impediment> impediments;
        public List<Lesson> lessons;
        public List<Raci> raci;
        public List<StoryMapItem> storyMap;
        public List<PokerRound> poker;
        public List<PortfolioProject> portfolio;
        public List<WikiSpace> wikiSpaces;
        public List<WikiPage> wikiPages;
        public List<TeamHealth> teamHealth;
        public List<Deployment> deployments;
        public List<Incident> incidents;
        public List<IshikawaCat> ishikawaCats;
        public List<IshikawaCause> ishikawa;
        public List<Board> boards;
        public com.fasterxml.jackson.databind.JsonNode board;
        public BudgetDto budget;
        public Integer ttmTarget;
    }

    /** PUT body is {"state": {...}, "baseVersion": N} — baseVersion enables optimistic concurrency. */
    @JsonIgnoreProperties(ignoreUnknown = true)
    public static class StateEnvelope {
        public StateDto state;
        public Long baseVersion;
    }

    public static class StateResponse {
        public long version;
        public StateDto state;
        public String updatedAt;
        public StateResponse(long version, StateDto state, String updatedAt) {
            this.version = version; this.state = state; this.updatedAt = updatedAt;
        }
    }

    public static class PutResponse {
        public long version;
        public String updatedAt;
        public PutResponse(long version, String updatedAt) {
            this.version = version; this.updatedAt = updatedAt;
        }
    }
}
