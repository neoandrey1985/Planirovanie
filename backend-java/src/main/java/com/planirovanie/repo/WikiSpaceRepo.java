package com.planirovanie.repo;

import com.planirovanie.entity.WikiSpace;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

public interface WikiSpaceRepo extends JpaRepository<WikiSpace, Long> {
    List<WikiSpace> findAllByOrderByOrdAsc();
}
