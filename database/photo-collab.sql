-- ==========================================
-- RESET COMPLET
-- ==========================================

DROP TABLE IF EXISTS Validations CASCADE;
DROP TABLE IF EXISTS Timeline_Events CASCADE;
DROP TABLE IF EXISTS Comments CASCADE;
DROP TABLE IF EXISTS Likes CASCADE;
DROP TABLE IF EXISTS Photos CASCADE;
DROP TABLE IF EXISTS Project_Members CASCADE;
DROP TABLE IF EXISTS Projects CASCADE;
DROP TABLE IF EXISTS Users CASCADE;

DROP FUNCTION IF EXISTS update_photo_likes_count() CASCADE;
DROP FUNCTION IF EXISTS update_photo_comments_count() CASCADE;
DROP FUNCTION IF EXISTS update_project_modification_date() CASCADE;


-- TABLE USERS
-- ===========

CREATE TABLE Users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    nom VARCHAR(100) NOT NULL,
    prenom VARCHAR(100),
    avatar_url VARCHAR(500),
    role VARCHAR(50) CHECK (role IN ('admin','manager','developer','designer','client')),
    date_inscription TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    derniere_connexion TIMESTAMP,
    est_actif BOOLEAN DEFAULT true
);

CREATE INDEX idx_users_email ON Users(email);

-- TABLE PROJECTS
-- ==============

CREATE TABLE Projects (
    id SERIAL PRIMARY KEY,
    nom VARCHAR(200) NOT NULL,
    description TEXT,
    date_creation TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    date_modification TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    owner_id INTEGER NOT NULL REFERENCES Users(id) ON DELETE CASCADE,
    statut VARCHAR(50) CHECK (statut IN ('actif','archive','en_pause')) DEFAULT 'actif',
    couleur VARCHAR(7)
);


-- TABLE PROJECT_MEMBERS
-- =====================

CREATE TABLE Project_Members (
    id SERIAL PRIMARY KEY,
    project_id INTEGER REFERENCES Projects(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES Users(id) ON DELETE CASCADE,
    role_projet VARCHAR(50) DEFAULT 'collaborateur',
    UNIQUE(project_id,user_id)
);


-- TABLE PHOTOS
-- ============

CREATE TABLE Photos (
    id SERIAL PRIMARY KEY,
    titre VARCHAR(200),
    description TEXT,
    fichier_path VARCHAR(500) NOT NULL,
    project_id INTEGER REFERENCES Projects(id) ON DELETE CASCADE,
    uploaded_by INTEGER REFERENCES Users(id) ON DELETE CASCADE,
    date_upload TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    nb_likes INTEGER DEFAULT 0,
    nb_commentaires INTEGER DEFAULT 0
);


-- TABLE LIKES
-- ===========

CREATE TABLE Likes (
    id SERIAL PRIMARY KEY,
    photo_id INTEGER REFERENCES Photos(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES Users(id) ON DELETE CASCADE,
    date_like TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(photo_id,user_id)
);


-- TABLE COMMENTS
-- ==============

CREATE TABLE Comments (
    id SERIAL PRIMARY KEY,
    photo_id INTEGER REFERENCES Photos(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES Users(id) ON DELETE CASCADE,
    contenu TEXT NOT NULL,
    est_supprime BOOLEAN DEFAULT false
);


--=======================================================================
--=======================================================================

-- TABLE TIMELINE_EVENTS (Événements timeline)
-- ===============================================
CREATE TABLE Timeline_Events (
    id SERIAL PRIMARY KEY,
    project_id INTEGER NOT NULL,
    photo_id INTEGER,
    user_id INTEGER NOT NULL,
    type_evenement VARCHAR(50) CHECK (type_evenement IN ('upload', 'validation', 'commentaire', 'like', 'modification', 'suppression')) NOT NULL,
    action_description TEXT,
    metadata JSON,
    date_evenement TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    FOREIGN KEY (project_id) REFERENCES Users(id) ON DELETE CASCADE,
    FOREIGN KEY (photo_id) REFERENCES Photos(id) ON DELETE SET NULL,
    FOREIGN KEY (user_id) REFERENCES Users(id) ON DELETE CASCADE
);

-- Index pour performance
CREATE INDEX idx_timeline_project ON Timeline_Events(project_id);
CREATE INDEX idx_timeline_photo ON Timeline_Events(photo_id);
CREATE INDEX idx_timeline_date ON Timeline_Events(date_evenement DESC);
CREATE INDEX idx_timeline_type ON Timeline_Events(type_evenement);



-- TABLE VALIDATIONS
-- =================
CREATE TABLE Validations (
    id SERIAL PRIMARY KEY,
    photo_id INTEGER NOT NULL,
    validator_id INTEGER NOT NULL,
    statut VARCHAR(50) CHECK (statut IN ('en_attente', 'approuve', 'rejete', 'revisions_demandees')) DEFAULT 'en_attente',
    commentaire TEXT,
    date_demande TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    date_validation TIMESTAMP,
    priorite VARCHAR(20) CHECK (priorite IN ('basse', 'normale', 'haute')) DEFAULT 'normale',

    FOREIGN KEY (photo_id) REFERENCES Photos(id) ON DELETE CASCADE,
    FOREIGN KEY (validator_id) REFERENCES Users(id) ON DELETE CASCADE
);

-- Index pour performance
CREATE INDEX idx_validations_photo ON Validations(photo_id);
CREATE INDEX idx_validations_validator ON Validations(validator_id);
CREATE INDEX idx_validations_statut ON Validations(statut);
CREATE INDEX idx_validations_priorite ON Validations(priorite);



--=======================================================================
--=======================================================================




-- ==========================================
-- TRIGGER LIKES
-- ==========================================

CREATE OR REPLACE FUNCTION update_photo_likes_count()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        UPDATE Photos SET nb_likes = nb_likes + 1 WHERE id = NEW.photo_id;
    ELSE
        UPDATE Photos SET nb_likes = nb_likes - 1 WHERE id = OLD.photo_id;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_likes
AFTER INSERT OR DELETE ON Likes
FOR EACH ROW EXECUTE FUNCTION update_photo_likes_count();

-- ==========================================
-- TRIGGER COMMENTS
-- ==========================================

CREATE OR REPLACE FUNCTION update_photo_comments_count()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        UPDATE Photos SET nb_commentaires = nb_commentaires + 1 WHERE id = NEW.photo_id;
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_comments
AFTER INSERT ON Comments
FOR EACH ROW EXECUTE FUNCTION update_photo_comments_count();

-- ==========================================
-- TRIGGER DATE MODIFICATION PROJET
-- ==========================================

CREATE OR REPLACE FUNCTION update_project_modification_date()
RETURNS TRIGGER AS $$
BEGIN
    UPDATE Projects SET date_modification = CURRENT_TIMESTAMP WHERE id = NEW.project_id;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_project_update
AFTER INSERT ON Photos
FOR EACH ROW EXECUTE FUNCTION update_project_modification_date();

-- ===============
-- DONNÉES DE TEST
-- ===============

INSERT INTO Users(email,password_hash,nom,prenom,role) VALUES
('admin@test.com','x','Admin','Sys','admin'),
('marie@test.com','x','Dupont','Marie','designer'),
('jean@test.com','x','Martin','Jean','developer');

INSERT INTO Projects(nom,description,owner_id) VALUES
('Projet Test','Projet de démonstration',1);

INSERT INTO Project_Members(project_id,user_id) VALUES
(1,1),(1,2),(1,3);
