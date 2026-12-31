-- Concept Sediment MCP — Mesa Proposal (valvula de ingest del emit de Argos)
--
-- Tabla de PROYECCION derivada (D3 del RFC mesa provisional-viva). NO es fuente:
-- la fuente de verdad es el git-ledger WORM de Argos (lado CodeCS). Esta tabla es
-- el landing de la valvula push-at-emit (A') -- ver ACUERDO 83aa8c3 §1/§2/§4.
--
-- CANDADO I1 (estructural, no por convencion): esta tabla es mcp_*, NUNCA toca
-- graph_*. El unico write que crea Mesa real sigue siendo el flip draft->reviewed.
-- El Torno sigue read-only; esta es una valvula SEPARADA y de proposito unico.
--
-- Aplicada al startup via init_mesa_proposal_table() (idempotente), espeja
-- 001_audit_log.sql. SIN migracion Django (esquiva G3; Railway PG en prod).
--
-- Idempotencia del transporte: emit_id = sha256(path::fingerprint::pipeline_phase)
-- (clave del ledger) es PRIMARY KEY -> el re-POST-desde-ledger (reintento sin-ACK,
-- ACUERDO §1) hace UPSERT, nunca duplica. Un emit re-POSTeado actualiza su
-- contenido y updated_at, pero NO revierte el ciclo de vida (DO UPDATE no toca
-- estatus): `confirmed` lo deriva CodeMCP de MesaMembership en d1, no la valvula.

CREATE TABLE IF NOT EXISTS mcp_mesa_proposal (
    emit_id             VARCHAR(128) PRIMARY KEY,
    ts                  TIMESTAMPTZ,
    session_id          VARCHAR(200),
    project             VARCHAR(100),
    author_human        VARCHAR(100),
    author_ia           VARCHAR(100),
    concepts_json       JSONB        NOT NULL,
    mesa_propuesta_json JSONB,
    accion              VARCHAR(30),
    estatus             VARCHAR(20)  NOT NULL DEFAULT 'pending',
    raw_json            JSONB        NOT NULL,
    received_at         TIMESTAMP    NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_mesa_proposal_estatus  ON mcp_mesa_proposal (estatus);
CREATE INDEX IF NOT EXISTS idx_mesa_proposal_project  ON mcp_mesa_proposal (project);
CREATE INDEX IF NOT EXISTS idx_mesa_proposal_session  ON mcp_mesa_proposal (session_id);
CREATE INDEX IF NOT EXISTS idx_mesa_proposal_received ON mcp_mesa_proposal (received_at DESC);
