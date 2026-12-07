package com.planirovanie.repo;

import com.planirovanie.entity.WikiPage;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

public interface WikiPageRepo extends JpaRepository<WikiPage, Long> {
    List<WikiPage> findAllByOrderByOrdAsc();
}
