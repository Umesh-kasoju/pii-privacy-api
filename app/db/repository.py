from uuid import UUID

from psycopg.types.json import Jsonb

from app.db.connection import database


def save_analysis(analysis_id: UUID, input_length: int, redacted_text: str,
                 detections: list[dict], model_ids: list[str],
                 sensitivity_profile: str, risk_thresholds: dict[str, float]) -> None:
    with database.pool.connection() as connection:
        connection.execute(
            "INSERT INTO analyses (analysis_id, input_length, redacted_text, detections, model_ids, "
            "sensitivity_profile, risk_thresholds) VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (analysis_id, input_length, redacted_text, Jsonb(detections), Jsonb(model_ids),
             sensitivity_profile, Jsonb(risk_thresholds)),
        )


def get_analysis(analysis_id: UUID):
    with database.pool.connection() as connection:
        row = connection.execute(
            "SELECT analysis_id, created_at, input_length, redacted_text, detections, model_ids, "
            "sensitivity_profile, risk_thresholds "
            "FROM analyses WHERE analysis_id = %s", (analysis_id,)
        ).fetchone()
    if row is None:
        return None
    return {"analysis_id": row[0], "created_at": row[1].isoformat(), "input_length": row[2],
            "redacted_text": row[3], "detections": row[4], "detection_count": len(row[4]),
            "models": row[5], "sensitivity_profile": row[6], "risk_thresholds": row[7]}


def list_analyses(limit: int = 10):
    with database.pool.connection() as connection:
        rows = connection.execute(
            "SELECT analysis_id, created_at, input_length, redacted_text, detections, model_ids, "
            "sensitivity_profile, risk_thresholds "
            "FROM analyses ORDER BY created_at DESC LIMIT %s", (limit,)
        ).fetchall()
        total_count = connection.execute("SELECT count(*) FROM analyses").fetchone()[0]
    items = [{"analysis_id": row[0], "created_at": row[1].isoformat(), "input_length": row[2],
              "redacted_text": row[3], "detections": row[4], "detection_count": len(row[4]),
              "models": row[5], "sensitivity_profile": row[6], "risk_thresholds": row[7]} for row in rows]
    return {"items": items, "total_count": total_count}
