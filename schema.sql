-- =====================================================================
--  SCHOLARSHIP PORTAL  -  MySQL / MariaDB database for phpMyAdmin (XAMPP)
--  Built from the "Schema" page of scholarship_fixed.drawio
--
--  HOW TO IMPORT
--    phpMyAdmin > open the SERVER home page (not inside a database)
--    > Import > choose this file > Go.
--    It creates the database `scholarship_portal` and everything in it.
--
--  NOTES
--    * Table and column names are lower_snake_case (the diagram uses
--      UPPER CASE) so they behave the same on Windows and Linux.
--    * 33 tables (32 from the diagram + `admin`, added for the single admin login), InnoDB, utf8mb4.
--    * `student.username` was added so students can log in with a username (email still works).
--    * Derived attributes from the EER (age, days_remaining, is_open,
--      wishlist_count, avg_rating, seats_left, days_to_deadline) are NOT
--      columns; they are exposed by the views at the very bottom.
--    * ENUM value lists are my choice (the diagram has no domains).
--      Edit them freely; keep funding_type / degree_level / event_type
--      in step with the subtype tables.
--    * CHECK constraints are enforced on MySQL 8.0.16+ and MariaDB 10.2+.
--      Older versions accept and silently ignore them.
-- =====================================================================

SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS `scholarship_portal`
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE `scholarship_portal`;

-- ---------------------------------------------------------------------
--  OPTIONAL RESET: uncomment to wipe and rebuild from scratch.
-- ---------------------------------------------------------------------
-- SET FOREIGN_KEY_CHECKS = 0;
-- DROP VIEW  IF EXISTS `v_application`, `v_event`, `v_student`, `v_scholarship`;
-- DROP TABLE IF EXISTS `admin`, `review`, `eligibility_check_failed_criteria`, `eligibility_check`,
--   `application_status_log`, `application_document`, `application`, `registers_for`, `saves`,
--   `phd_student`, `masters_student`, `undergrad_student`, `student_language`, `student`,
--   `seminar`, `webinar`, `scholarship_fair`, `event_scholarship`, `event`,
--   `alumni_achievement`, `news_article`, `news_item`, `covers`, `scholarship_required_doc`,
--   `criteria_degree_level`, `criteria_language_req`, `eligibility_criteria`,
--   `partially_funded`, `fully_funded`, `scholarship`, `subject`,
--   `university_contact_email`, `university`;
-- SET FOREIGN_KEY_CHECKS = 1;

-- =====================================================================
--  1. UNIVERSITY
-- =====================================================================
CREATE TABLE `university` (
  `university_id`    INT UNSIGNED      NOT NULL AUTO_INCREMENT,
  `name`             VARCHAR(200)      NOT NULL,
  `website`          VARCHAR(500)      NULL,
  `world_ranking`    SMALLINT UNSIGNED NULL,
  `established_year` SMALLINT UNSIGNED NULL,
  `city`             VARCHAR(100)      NOT NULL,   -- location.city
  `address`          VARCHAR(255)      NULL,       -- location.address
  PRIMARY KEY (`university_id`),
  CONSTRAINT `chk_university_ranking` CHECK (`world_ranking` >= 1),
  CONSTRAINT `chk_university_year`    CHECK (`established_year` BETWEEN 1000 AND 2100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- multivalued attribute contact_email
CREATE TABLE `university_contact_email` (
  `university_id` INT UNSIGNED NOT NULL,
  `contact_email` VARCHAR(255) NOT NULL,
  PRIMARY KEY (`university_id`, `contact_email`),
  CONSTRAINT `fk_uce_university` FOREIGN KEY (`university_id`)
    REFERENCES `university` (`university_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
--  2. SUBJECT
-- =====================================================================
CREATE TABLE `subject` (
  `subject_id`     INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `name`           VARCHAR(150) NOT NULL,
  `field_category` VARCHAR(100) NOT NULL,
  PRIMARY KEY (`subject_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
--  3. SCHOLARSHIP  (+ funding subtypes)
--     A new session of a scholarship is a NEW row here.
-- =====================================================================
CREATE TABLE `scholarship` (
  `scholarship_id`  INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  `university_id`   INT UNSIGNED  NOT NULL,                       -- OFFERS (mandatory)
  `title`           VARCHAR(200)  NOT NULL,
  `description`     TEXT          NULL,
  `currency`        CHAR(3)       NULL,                           -- ISO code, e.g. USD
  `posted_on`       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `funding_type`    ENUM('Fully Funded','Partially Funded') NOT NULL,
  `funding_amount`  DECIMAL(12,2) NULL,
  `deadline`        DATE          NOT NULL,
  `application_url` VARCHAR(500)  NULL,
  PRIMARY KEY (`scholarship_id`),
  KEY `idx_scholarship_deadline` (`deadline`),
  CONSTRAINT `fk_scholarship_university` FOREIGN KEY (`university_id`)
    REFERENCES `university` (`university_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_scholarship_amount` CHECK (`funding_amount` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `fully_funded` (
  `scholarship_id`  INT UNSIGNED  NOT NULL,
  `covers_tuition`  TINYINT(1)    NOT NULL DEFAULT 0,
  `covers_housing`  TINYINT(1)    NOT NULL DEFAULT 0,
  `covers_travel`   TINYINT(1)    NOT NULL DEFAULT 0,
  `monthly_stipend` DECIMAL(10,2) NULL,
  PRIMARY KEY (`scholarship_id`),
  CONSTRAINT `fk_fully_scholarship` FOREIGN KEY (`scholarship_id`)
    REFERENCES `scholarship` (`scholarship_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_fully_stipend` CHECK (`monthly_stipend` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `partially_funded` (
  `scholarship_id`     INT UNSIGNED  NOT NULL,
  `percentage_covered` DECIMAL(5,2)  NOT NULL,
  `maximum_cap_amount` DECIMAL(12,2) NULL,
  PRIMARY KEY (`scholarship_id`),
  CONSTRAINT `fk_partially_scholarship` FOREIGN KEY (`scholarship_id`)
    REFERENCES `scholarship` (`scholarship_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_partially_pct` CHECK (`percentage_covered` BETWEEN 0 AND 100),
  CONSTRAINT `chk_partially_cap` CHECK (`maximum_cap_amount` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- multivalued attribute required_documents
CREATE TABLE `scholarship_required_doc` (
  `scholarship_id`    INT UNSIGNED NOT NULL,
  `required_document` VARCHAR(100) NOT NULL,
  PRIMARY KEY (`scholarship_id`, `required_document`),
  CONSTRAINT `fk_srd_scholarship` FOREIGN KEY (`scholarship_id`)
    REFERENCES `scholarship` (`scholarship_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- COVERS (scholarship M : N subject)
CREATE TABLE `covers` (
  `scholarship_id` INT UNSIGNED NOT NULL,
  `subject_id`     INT UNSIGNED NOT NULL,
  PRIMARY KEY (`scholarship_id`, `subject_id`),
  CONSTRAINT `fk_covers_scholarship` FOREIGN KEY (`scholarship_id`)
    REFERENCES `scholarship` (`scholarship_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_covers_subject` FOREIGN KEY (`subject_id`)
    REFERENCES `subject` (`subject_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
--  4. ELIGIBILITY CRITERIA  (1 : 1 with scholarship)
-- =====================================================================
CREATE TABLE `eligibility_criteria` (
  `criteria_id`        INT UNSIGNED     NOT NULL AUTO_INCREMENT,
  `scholarship_id`     INT UNSIGNED     NOT NULL,                  -- DEFINES (mandatory)
  `max_age`            TINYINT UNSIGNED NULL,
  `gender_requirement` ENUM('Any','Male','Female','Other') NOT NULL DEFAULT 'Any',
  `min_gpa`            DECIMAL(4,2)     NULL,
  `other_requirements` TEXT             NULL,
  PRIMARY KEY (`criteria_id`),
  UNIQUE KEY `uq_criteria_scholarship` (`scholarship_id`),
  CONSTRAINT `fk_criteria_scholarship` FOREIGN KEY (`scholarship_id`)
    REFERENCES `scholarship` (`scholarship_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_criteria_age` CHECK (`max_age` > 0),
  CONSTRAINT `chk_criteria_gpa` CHECK (`min_gpa` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- multivalued composite language_requirements {test_type, min_score}
CREATE TABLE `criteria_language_req` (
  `criteria_id` INT UNSIGNED NOT NULL,
  `test_type`   VARCHAR(50)  NOT NULL,
  `min_score`   DECIMAL(5,2) NOT NULL,
  PRIMARY KEY (`criteria_id`, `test_type`),
  CONSTRAINT `fk_clr_criteria` FOREIGN KEY (`criteria_id`)
    REFERENCES `eligibility_criteria` (`criteria_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_clr_score` CHECK (`min_score` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- multivalued attribute required_degree_levels
CREATE TABLE `criteria_degree_level` (
  `criteria_id`  INT UNSIGNED NOT NULL,
  `degree_level` ENUM('Undergraduate','Masters','PhD') NOT NULL,
  PRIMARY KEY (`criteria_id`, `degree_level`),
  CONSTRAINT `fk_cdl_criteria` FOREIGN KEY (`criteria_id`)
    REFERENCES `eligibility_criteria` (`criteria_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
--  5. NEWS  (NEWS_ITEM supertype; FEATURED_IN is optional)
-- =====================================================================
CREATE TABLE `news_item` (
  `news_id`        INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `scholarship_id` INT UNSIGNED NULL,
  `headline`       VARCHAR(255) NOT NULL,
  `content`        TEXT         NULL,
  `published_on`   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `category`       VARCHAR(50)  NULL,
  PRIMARY KEY (`news_id`),
  CONSTRAINT `fk_news_scholarship` FOREIGN KEY (`scholarship_id`)
    REFERENCES `scholarship` (`scholarship_id`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `news_article` (
  `news_id` INT UNSIGNED NOT NULL,
  `author`  VARCHAR(150) NULL,
  `source`  VARCHAR(150) NULL,
  PRIMARY KEY (`news_id`),
  CONSTRAINT `fk_article_news` FOREIGN KEY (`news_id`)
    REFERENCES `news_item` (`news_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `alumni_achievement` (
  `news_id`           INT UNSIGNED      NOT NULL,
  `alumni_name`       VARCHAR(150)      NOT NULL,
  `graduation_year`   SMALLINT UNSIGNED NULL,
  `achievement_title` VARCHAR(255)      NOT NULL,
  PRIMARY KEY (`news_id`),
  CONSTRAINT `fk_alumni_news` FOREIGN KEY (`news_id`)
    REFERENCES `news_item` (`news_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
--  6. EVENT  (supertype + Scholarship Fair / Webinar / Seminar)
-- =====================================================================
CREATE TABLE `event` (
  `event_id`       INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `university_id`  INT UNSIGNED NOT NULL,                          -- ORGANIZES (mandatory)
  `title`          VARCHAR(200) NOT NULL,
  `description`    TEXT         NULL,
  `event_type`     ENUM('Scholarship Fair','Webinar','Seminar') NOT NULL,
  `capacity`       INT UNSIGNED NULL,
  `start_datetime` DATETIME     NOT NULL,
  `end_datetime`   DATETIME     NOT NULL,
  PRIMARY KEY (`event_id`),
  CONSTRAINT `fk_event_university` FOREIGN KEY (`university_id`)
    REFERENCES `university` (`university_id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `chk_event_capacity` CHECK (`capacity` > 0),
  CONSTRAINT `chk_event_dates`    CHECK (`end_datetime` > `start_datetime`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- PROMOTES (event M : N scholarship)
CREATE TABLE `event_scholarship` (
  `event_id`       INT UNSIGNED NOT NULL,
  `scholarship_id` INT UNSIGNED NOT NULL,
  PRIMARY KEY (`event_id`, `scholarship_id`),
  CONSTRAINT `fk_es_event` FOREIGN KEY (`event_id`)
    REFERENCES `event` (`event_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_es_scholarship` FOREIGN KEY (`scholarship_id`)
    REFERENCES `scholarship` (`scholarship_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `scholarship_fair` (
  `event_id`             INT UNSIGNED      NOT NULL,
  `venue`                VARCHAR(200)      NOT NULL,
  `number_of_exhibitors` SMALLINT UNSIGNED NULL,
  PRIMARY KEY (`event_id`),
  CONSTRAINT `fk_fair_event` FOREIGN KEY (`event_id`)
    REFERENCES `event` (`event_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `webinar` (
  `event_id`      INT UNSIGNED NOT NULL,
  `platform`      VARCHAR(50)  NOT NULL,
  `meeting_link`  VARCHAR(500) NULL,
  `recording_url` VARCHAR(500) NULL,
  `host_name`     VARCHAR(150) NULL,
  PRIMARY KEY (`event_id`),
  CONSTRAINT `fk_webinar_event` FOREIGN KEY (`event_id`)
    REFERENCES `event` (`event_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `seminar` (
  `event_id`  INT UNSIGNED NOT NULL,
  `speaker`   VARCHAR(150) NULL,
  `topic`     VARCHAR(200) NULL,
  `host_name` VARCHAR(150) NULL,
  PRIMARY KEY (`event_id`),
  CONSTRAINT `fk_seminar_event` FOREIGN KEY (`event_id`)
    REFERENCES `event` (`event_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
--  7. STUDENT  (+ Undergrad / Masters / PhD subtypes)
-- =====================================================================
CREATE TABLE `student` (
  `student_id`          INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `username`            VARCHAR(30)  NOT NULL,                     -- login name
  `subject_id`          INT UNSIGNED NULL,                         -- STUDIES (optional)
  `first_name`          VARCHAR(100) NOT NULL,                     -- full_name.first_name
  `last_name`           VARCHAR(100) NOT NULL,                     -- full_name.last_name
  `gender`              ENUM('Male','Female','Other') NULL,
  `degree_level`        ENUM('Undergraduate','Masters','PhD') NOT NULL,
  `email`               VARCHAR(255) NOT NULL,                     -- login identity
  `date_of_birth`       DATE         NOT NULL,
  `gpa`                 DECIMAL(4,2) NULL,
  `institution_attended` VARCHAR(200) NULL,
  `country`             VARCHAR(100) NOT NULL,
  `password_hash`       VARCHAR(255) NOT NULL,                     -- store a hash, never the password
  PRIMARY KEY (`student_id`),
  UNIQUE KEY `uq_student_email` (`email`),
  UNIQUE KEY `uq_student_username` (`username`),
  CONSTRAINT `fk_student_subject` FOREIGN KEY (`subject_id`)
    REFERENCES `subject` (`subject_id`) ON DELETE SET NULL ON UPDATE CASCADE,
  CONSTRAINT `chk_student_gpa` CHECK (`gpa` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- multivalued composite language_proficiencies {language, test_type, score}
CREATE TABLE `student_language` (
  `student_id` INT UNSIGNED NOT NULL,
  `language`   VARCHAR(50)  NOT NULL,
  `test_type`  VARCHAR(50)  NOT NULL,
  `score`      DECIMAL(5,2) NOT NULL,
  PRIMARY KEY (`student_id`, `language`, `test_type`),
  CONSTRAINT `fk_sl_student` FOREIGN KEY (`student_id`)
    REFERENCES `student` (`student_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_sl_score` CHECK (`score` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `undergrad_student` (
  `student_id`      INT UNSIGNED NOT NULL,
  `high_school_name` VARCHAR(200) NULL,
  `high_school_gpa` DECIMAL(4,2) NULL,
  `intended_major`  VARCHAR(150) NULL,
  PRIMARY KEY (`student_id`),
  CONSTRAINT `fk_ug_student` FOREIGN KEY (`student_id`)
    REFERENCES `student` (`student_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_ug_gpa` CHECK (`high_school_gpa` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `masters_student` (
  `student_id`          INT UNSIGNED NOT NULL,
  `bachelor_degree`     VARCHAR(150) NULL,
  `bachelor_institution` VARCHAR(200) NULL,
  `bachelor_gpa`        DECIMAL(4,2) NULL,
  `thesis_interest`     VARCHAR(255) NULL,
  PRIMARY KEY (`student_id`),
  CONSTRAINT `fk_ms_student` FOREIGN KEY (`student_id`)
    REFERENCES `student` (`student_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_ms_gpa` CHECK (`bachelor_gpa` >= 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `phd_student` (
  `student_id`            INT UNSIGNED      NOT NULL,
  `masters_degree`        VARCHAR(150)      NULL,
  `research_area`         VARCHAR(200)      NULL,
  `publication_count`     SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `supervisor_preference` VARCHAR(150)      NULL,
  PRIMARY KEY (`student_id`),
  CONSTRAINT `fk_phd_student` FOREIGN KEY (`student_id`)
    REFERENCES `student` (`student_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
--  8. STUDENT <-> SCHOLARSHIP / EVENT  (M : N relationships)
-- =====================================================================
-- SAVES (wishlist)
CREATE TABLE `saves` (
  `student_id`     INT UNSIGNED NOT NULL,
  `scholarship_id` INT UNSIGNED NOT NULL,
  `added_on`       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `note`           VARCHAR(500) NULL,
  PRIMARY KEY (`student_id`, `scholarship_id`),
  CONSTRAINT `fk_saves_student` FOREIGN KEY (`student_id`)
    REFERENCES `student` (`student_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_saves_scholarship` FOREIGN KEY (`scholarship_id`)
    REFERENCES `scholarship` (`scholarship_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- REGISTERS_FOR
CREATE TABLE `registers_for` (
  `student_id`        INT UNSIGNED NOT NULL,
  `event_id`          INT UNSIGNED NOT NULL,
  `registered_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `attendance_status` ENUM('Registered','Attended','No Show','Cancelled') NOT NULL DEFAULT 'Registered',
  PRIMARY KEY (`student_id`, `event_id`),
  CONSTRAINT `fk_rf_student` FOREIGN KEY (`student_id`)
    REFERENCES `student` (`student_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_rf_event` FOREIGN KEY (`event_id`)
    REFERENCES `event` (`event_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
--  9. APPLICATION  (+ weak entities: documents, status log)
--     UNIQUE (student_id, scholarship_id): one application per student
--     per scholarship session. Next session = new scholarship row.
-- =====================================================================
CREATE TABLE `application` (
  `application_id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id`     INT UNSIGNED NOT NULL,                          -- SUBMITS (mandatory)
  `scholarship_id` INT UNSIGNED NOT NULL,                          -- RECEIVES (mandatory)
  `status`         ENUM('Draft','Submitted','Under Review','Accepted','Rejected','Withdrawn')
                   NOT NULL DEFAULT 'Draft',                       -- current status (history in the log)
  `submitted_on`   DATETIME     NULL,
  `progress_note`  VARCHAR(500) NULL,
  `reminder_date`  DATE         NULL,
  PRIMARY KEY (`application_id`),
  UNIQUE KEY `uq_application_student_scholarship` (`student_id`, `scholarship_id`),
  KEY `idx_application_scholarship` (`scholarship_id`),
  CONSTRAINT `fk_application_student` FOREIGN KEY (`student_id`)
    REFERENCES `student` (`student_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_application_scholarship` FOREIGN KEY (`scholarship_id`)
    REFERENCES `scholarship` (`scholarship_id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- weak entity: partial key doc_no is numbered per application.
-- Next number:  SELECT COALESCE(MAX(doc_no),0)+1 FROM application_document WHERE application_id = ?;
CREATE TABLE `application_document` (
  `application_id`      INT UNSIGNED      NOT NULL,
  `doc_no`              SMALLINT UNSIGNED NOT NULL,
  `doc_type`            VARCHAR(100)      NOT NULL,
  `file_name`           VARCHAR(255)      NOT NULL,
  `uploaded_on`         DATETIME          NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `verification_status` ENUM('Pending','Verified','Rejected') NOT NULL DEFAULT 'Pending',
  `file_path`           VARCHAR(500)      NOT NULL,
  PRIMARY KEY (`application_id`, `doc_no`),
  CONSTRAINT `fk_appdoc_application` FOREIGN KEY (`application_id`)
    REFERENCES `application` (`application_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- weak entity: partial key log_no is numbered per application.
-- Next number:  SELECT COALESCE(MAX(log_no),0)+1 FROM application_status_log WHERE application_id = ?;
CREATE TABLE `application_status_log` (
  `application_id` INT UNSIGNED      NOT NULL,
  `log_no`         SMALLINT UNSIGNED NOT NULL,
  `status`         ENUM('Draft','Submitted','Under Review','Accepted','Rejected','Withdrawn') NOT NULL,
  `changed_on`     DATETIME          NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `note`           VARCHAR(500)      NULL,
  PRIMARY KEY (`application_id`, `log_no`),
  CONSTRAINT `fk_log_application` FOREIGN KEY (`application_id`)
    REFERENCES `application` (`application_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
--  10. ELIGIBILITY CHECK
-- =====================================================================
CREATE TABLE `eligibility_check` (
  `check_id`       INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `student_id`     INT UNSIGNED NOT NULL,                          -- RUNS (mandatory)
  `scholarship_id` INT UNSIGNED NOT NULL,                          -- CHECKED_AGAINST (mandatory)
  `checked_on`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `result`         ENUM('Eligible','Not Eligible') NOT NULL,
  `match_score`    DECIMAL(5,2) NULL,
  PRIMARY KEY (`check_id`),
  KEY `idx_check_student` (`student_id`),
  KEY `idx_check_scholarship` (`scholarship_id`),
  CONSTRAINT `fk_check_student` FOREIGN KEY (`student_id`)
    REFERENCES `student` (`student_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_check_scholarship` FOREIGN KEY (`scholarship_id`)
    REFERENCES `scholarship` (`scholarship_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_check_score` CHECK (`match_score` BETWEEN 0 AND 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- multivalued attribute failed_criteria
CREATE TABLE `eligibility_check_failed_criteria` (
  `check_id`         INT UNSIGNED NOT NULL,
  `failed_criterion` VARCHAR(100) NOT NULL,
  PRIMARY KEY (`check_id`, `failed_criterion`),
  CONSTRAINT `fk_ecfc_check` FOREIGN KEY (`check_id`)
    REFERENCES `eligibility_check` (`check_id`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
--  11. REVIEW  (scholarship reviews only)
--      UNIQUE (student_id, scholarship_id): one review per student per
--      scholarship. Editing = UPDATE the same row; updated_on stays NULL
--      until the first edit, then refreshes automatically.
-- =====================================================================
CREATE TABLE `review` (
  `review_id`      INT UNSIGNED     NOT NULL AUTO_INCREMENT,
  `student_id`     INT UNSIGNED     NOT NULL,                      -- WRITES (mandatory)
  `scholarship_id` INT UNSIGNED     NOT NULL,                      -- REVIEWS_SCHOLARSHIP (mandatory)
  `rating`         TINYINT UNSIGNED NOT NULL,
  `title`          VARCHAR(150)     NULL,
  `comment`        TEXT             NULL,
  `posted_on`      DATETIME         NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_on`     DATETIME         NULL DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`review_id`),
  UNIQUE KEY `uq_review_student_scholarship` (`student_id`, `scholarship_id`),
  KEY `idx_review_scholarship` (`scholarship_id`),
  CONSTRAINT `fk_review_student` FOREIGN KEY (`student_id`)
    REFERENCES `student` (`student_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `fk_review_scholarship` FOREIGN KEY (`scholarship_id`)
    REFERENCES `scholarship` (`scholarship_id`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `chk_review_rating` CHECK (`rating` BETWEEN 1 AND 5)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
--  VIEWS FOR THE DERIVED ATTRIBUTES (dashed ovals in the EER)
--  Query these instead of the base tables when you need the values.
-- =====================================================================
CREATE OR REPLACE VIEW `v_scholarship` AS
SELECT s.*,
       DATEDIFF(s.`deadline`, CURDATE())  AS `days_remaining`,
       (s.`deadline` >= CURDATE())        AS `is_open`,
       (SELECT COUNT(*) FROM `saves` sv
         WHERE sv.`scholarship_id` = s.`scholarship_id`)            AS `wishlist_count`,
       (SELECT ROUND(AVG(r.`rating`), 2) FROM `review` r
         WHERE r.`scholarship_id` = s.`scholarship_id`)             AS `avg_rating`
FROM `scholarship` s;

-- password_hash deliberately left out
CREATE OR REPLACE VIEW `v_student` AS
SELECT st.`student_id`, st.`username`, st.`subject_id`, st.`first_name`, st.`last_name`, st.`gender`,
       st.`degree_level`, st.`email`, st.`date_of_birth`, st.`gpa`,
       st.`institution_attended`, st.`country`,
       TIMESTAMPDIFF(YEAR, st.`date_of_birth`, CURDATE()) AS `age`
FROM `student` st;

CREATE OR REPLACE VIEW `v_event` AS
SELECT e.*,
       (e.`capacity` - (SELECT COUNT(*) FROM `registers_for` rf
                         WHERE rf.`event_id` = e.`event_id`
                           AND rf.`attendance_status` <> 'Cancelled')) AS `seats_left`
FROM `event` e;

CREATE OR REPLACE VIEW `v_application` AS
SELECT a.*,
       DATEDIFF(sc.`deadline`, CURDATE()) AS `days_to_deadline`
FROM `application` a
JOIN `scholarship` sc ON sc.`scholarship_id` = a.`scholarship_id`;

-- =====================================================================
--  ADMIN  (not in the EER: one account so staff can sign in)
--  Default login: username admin / password admin123  (change it after import)
-- =====================================================================
CREATE TABLE `admin` (
  `admin_id`      INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `username`      VARCHAR(30)  NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,                           -- a hash, never the password
  PRIMARY KEY (`admin_id`),
  UNIQUE KEY `uq_admin_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

INSERT INTO `admin` (`username`, `password_hash`) VALUES ('admin', 'pbkdf2:sha256:1000000$vf7ISuq1RcXzAKyh$746db3345b35527ff51f0372f07c82e160d9c76dedaa4adacf8abe2ea1880372');
