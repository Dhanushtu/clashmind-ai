"""Stateful service for Official CoC API Ingestion & War Attack Predictor (`Module 1 Extension`)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import DomainValidationError, NotFoundError
from app.ml.war_attack_predictor import (
    MIN_DISTINCT_WARS,
    MIN_WAR_ATTACK_ROWS,
    POST_ATTACK_FORBIDDEN_FEATURES,
    PRE_ATTACK_FEATURE_NAMES,
    PreAttackPredictorEngine,
)
from app.models.war_predictor import (
    CocApiSnapshot,
    HistoricalWarAttack,
    WarAttackPredictionLog,
    WarPredictorModelArtifact,
)
from app.schemas.war_predictor import (
    HistoricalWarAttackRead,
    IngestResultResponse,
    VerifiedBatchIngestRequest,
    WarAttackPredictionRequest,
    WarAttackPredictionResponse,
    WarPredictorModelRead,
    WarPredictorStatusRead,
)
from app.services.coc_api_client import ClashOfClansApiClient, normalize_clan_tag


def _attack_orm_to_dict(row: HistoricalWarAttack) -> dict[str, Any]:
    return {
        "war_key": row.war_key,
        "clan_tag": row.clan_tag,
        "opponent_tag": row.opponent_tag,
        "war_state": row.war_state,
        "war_size": row.war_size,
        "attacks_per_member": row.attacks_per_member,
        "attacker_tag": row.attacker_tag,
        "attacker_name": row.attacker_name,
        "attacker_th": row.attacker_th,
        "attacker_map_pos": row.attacker_map_pos,
        "attacker_hero_sum": row.attacker_hero_sum,
        "attacker_exp_level": row.attacker_exp_level,
        "defender_tag": row.defender_tag,
        "defender_name": row.defender_name,
        "defender_th": row.defender_th,
        "defender_map_pos": row.defender_map_pos,
        "defender_hero_sum": row.defender_hero_sum,
        "attack_order": row.attack_order,
        "is_cleanup_attempt": row.is_cleanup_attempt,
        "prior_best_stars_on_defender": row.prior_best_stars_on_defender,
        "prior_best_destruction_on_defender": row.prior_best_destruction_on_defender,
        "stars": row.stars,
        "destruction_pct": row.destruction_pct,
        "duration_seconds": row.duration_seconds,
    }


def _model_artifact_to_read(row: WarPredictorModelArtifact) -> WarPredictorModelRead:
    return WarPredictorModelRead(
        id=row.id,
        model_version=row.model_version,
        mode=row.mode,
        status=row.status,
        algorithm=row.algorithm,
        dataset_rows=row.dataset_rows,
        distinct_wars=row.distinct_wars,
        positive_rate=row.positive_rate,
        feature_names=list(row.feature_names_json or []),
        forbidden_post_attack_features=list(row.forbidden_post_attack_features_json or []),
        metrics=dict(row.metrics_json or {}),
        feature_importances=list(row.feature_importances_json or []),
        notes=row.notes,
        trained_at=row.trained_at,
    )


class WarPredictorService:
    """Coordinates real CoC API polling, deduplicated SQLite storage, ML training, and strict prediction."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        api_client: ClashOfClansApiClient | None = None,
        engine: PreAttackPredictorEngine | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._api = api_client or ClashOfClansApiClient(settings=self._settings)
        self._engine = engine or PreAttackPredictorEngine(settings=self._settings)

    def _dataset_counts(self, db: Session) -> tuple[int, int, float | None]:
        rows = db.scalars(select(HistoricalWarAttack)).all()
        n = len(rows)
        if n == 0:
            return 0, 0, None
        wars = {r.war_key for r in rows}
        pos = sum(1 for r in rows if r.stars == 3)
        return n, len(wars), round(pos / n, 4)

    def get_status(self, db: Session) -> WarPredictorStatusRead:
        total, distinct_wars, rate = self._dataset_counts(db)
        rows = db.scalars(select(HistoricalWarAttack)).all()
        ok, _, _ = self._engine.check_data_sufficiency([_attack_orm_to_dict(r) for r in rows])
        latest = db.scalar(
            select(WarPredictorModelArtifact).order_by(WarPredictorModelArtifact.id.desc())
        )
        snaps = int(db.scalar(select(func.count()).select_from(CocApiSnapshot)) or 0)
        return WarPredictorStatusRead(
            coc_api_configured=self._api.is_configured(),
            coc_api_base_url=self._settings.coc_api_base_url,
            dataset_rows=total,
            distinct_wars=distinct_wars,
            three_star_rate=rate,
            min_rows_required=MIN_WAR_ATTACK_ROWS,
            min_wars_required=MIN_DISTINCT_WARS,
            mode_1_ready=ok,
            mode_2_status="NOT_IMPLEMENTED",
            mode_2_note=(
                "Mode 2 (In-Attack Live Predictor) is NOT IMPLEMENTED: no verified live raid frame/troop-HP "
                "training stream is available."
            ),
            latest_model=_model_artifact_to_read(latest) if latest else None,
            recent_snapshots_count=snaps,
        )

    def _insert_deduplicated_attacks(
        self,
        db: Session,
        records: list[dict[str, Any]],
        *,
        source: str,
        snapshot_id: int | None = None,
    ) -> tuple[int, int]:
        inserted = 0
        skipped = 0
        for rec in records:
            war_key = str(rec["war_key"])
            att_tag = normalize_clan_tag(str(rec["attacker_tag"]))
            order = int(rec["attack_order"])
            exists = db.scalar(
                select(HistoricalWarAttack.id).where(
                    HistoricalWarAttack.war_key == war_key,
                    HistoricalWarAttack.attacker_tag == att_tag,
                    HistoricalWarAttack.attack_order == order,
                )
            )
            if exists is not None:
                skipped += 1
                continue
            db.add(
                HistoricalWarAttack(
                    war_key=war_key,
                    source=source,
                    snapshot_id=snapshot_id,
                    clan_tag=normalize_clan_tag(str(rec["clan_tag"])),
                    opponent_tag=normalize_clan_tag(str(rec["opponent_tag"])),
                    war_state=str(rec.get("war_state", "warEnded")),
                    war_size=int(rec.get("war_size", 15)),
                    attacks_per_member=int(rec.get("attacks_per_member", 2)),
                    attacker_tag=att_tag,
                    attacker_name=str(rec["attacker_name"]),
                    attacker_th=int(rec["attacker_th"]),
                    attacker_map_pos=int(rec["attacker_map_pos"]),
                    attacker_hero_sum=rec.get("attacker_hero_sum"),
                    attacker_exp_level=rec.get("attacker_exp_level"),
                    defender_tag=normalize_clan_tag(str(rec["defender_tag"])),
                    defender_name=str(rec["defender_name"]),
                    defender_th=int(rec["defender_th"]),
                    defender_map_pos=int(rec["defender_map_pos"]),
                    defender_hero_sum=rec.get("defender_hero_sum"),
                    attack_order=order,
                    is_cleanup_attempt=bool(rec.get("is_cleanup_attempt", False)),
                    prior_best_stars_on_defender=int(rec.get("prior_best_stars_on_defender", 0)),
                    prior_best_destruction_on_defender=float(rec.get("prior_best_destruction_on_defender", 0.0)),
                    stars=int(rec["stars"]),
                    destruction_pct=float(rec["destruction_pct"]),
                    duration_seconds=rec.get("duration_seconds"),
                )
            )
            inserted += 1
        return inserted, skipped

    def ingest_from_coc_api(self, db: Session, *, clan_tag: str) -> IngestResultResponse:
        """Poll official Clash of Clans `/currentwar` (+ `/members`), persist snapshot, deduplicate attacks."""
        clean_tag = normalize_clan_tag(clan_tag)
        war_outcome = self._api.fetch_current_war(clean_tag)
        member_meta: dict[str, dict[str, Any]] = {}
        try:
            members_outcome = self._api.fetch_members(clean_tag)
            for item in members_outcome.payload.get("items") or []:
                m_tag = str(item.get("tag") or "").upper()
                if m_tag:
                    member_meta[m_tag] = item
        except Exception:
            members_outcome = None

        war_state = str(war_outcome.payload.get("state") or "unknown")
        war_key = (
            self._api.build_war_key(war_outcome.payload)
            if war_state != "notInWar"
            else None
        )
        extracted = self._api.extract_war_attacks(
            war_outcome.payload,
            member_meta_by_tag=member_meta,
        )

        snap = CocApiSnapshot(
            clan_tag=clean_tag,
            endpoint=war_outcome.endpoint,
            war_key=war_key,
            http_status=war_outcome.http_status,
            war_state=war_state,
            extracted_attack_count=len(extracted),
            payload_json=war_outcome.payload,
        )
        db.add(snap)
        db.flush()

        inserted, skipped = self._insert_deduplicated_attacks(
            db,
            extracted,
            source="coc_official_api",
            snapshot_id=snap.id,
        )
        db.commit()

        total, distinct_wars, _ = self._dataset_counts(db)
        msg = (
            f"Polled {clean_tag} currentwar (state={war_state}): stored raw snapshot #{snap.id}, "
            f"inserted {inserted} new attack(s), skipped {skipped} duplicate(s)."
        )
        if war_state == "notInWar":
            msg += " Clan is currently notInWar; zero attacks recorded."

        return IngestResultResponse(
            status="INGESTED" if inserted > 0 or war_state != "notInWar" else "NO_ACTIVE_WAR",
            source="coc_official_api",
            clan_tag=clean_tag,
            war_key=war_key,
            war_state=war_state,
            inserted_count=inserted,
            skipped_duplicate_count=skipped,
            total_dataset_rows=total,
            distinct_wars=distinct_wars,
            message=msg,
        )

    def ingest_verified_records(
        self,
        db: Session,
        payload: VerifiedBatchIngestRequest,
    ) -> IngestResultResponse:
        """Persist user-supplied verified war-log records with strict duplicate prevention."""
        dicts = [r.model_dump() for r in payload.records]
        inserted, skipped = self._insert_deduplicated_attacks(
            db,
            dicts,
            source=payload.source_label,
            snapshot_id=None,
        )
        db.commit()
        total, distinct_wars, _ = self._dataset_counts(db)
        return IngestResultResponse(
            status="INGESTED",
            source=payload.source_label,
            inserted_count=inserted,
            skipped_duplicate_count=skipped,
            total_dataset_rows=total,
            distinct_wars=distinct_wars,
            message=(
                f"Stored {inserted} verified historical attack record(s) under source={payload.source_label!r} "
                f"({skipped} duplicate(s) skipped)."
            ),
        )

    def list_records(
        self,
        db: Session,
        *,
        war_key: str | None = None,
        limit: int = 100,
    ) -> list[HistoricalWarAttackRead]:
        stmt = select(HistoricalWarAttack).order_by(HistoricalWarAttack.id.desc()).limit(limit)
        if war_key:
            stmt = (
                select(HistoricalWarAttack)
                .where(HistoricalWarAttack.war_key == war_key)
                .order_by(HistoricalWarAttack.attack_order.asc())
                .limit(limit)
            )
        rows = db.scalars(stmt).all()
        return [HistoricalWarAttackRead.model_validate(r) for r in rows]

    def list_prediction_logs(
        self,
        db: Session,
        *,
        war_id: int | None = None,
        limit: int = 30,
    ) -> list[dict[str, Any]]:
        stmt = select(WarAttackPredictionLog).order_by(WarAttackPredictionLog.id.desc()).limit(limit)
        if war_id is not None:
            stmt = (
                select(WarAttackPredictionLog)
                .where(WarAttackPredictionLog.war_id == war_id)
                .order_by(WarAttackPredictionLog.id.desc())
                .limit(limit)
            )
        rows = db.scalars(stmt).all()
        return [
            {
                "id": r.id,
                "war_id": r.war_id,
                "mode": r.mode,
                "status": r.status,
                "model_version": r.model_version,
                "three_star_probability": r.three_star_probability,
                "confidence_band": r.confidence_band,
                "provenance_tag": r.provenance_tag,
                "input_features": dict(r.input_features_json or {}),
                "explanation": dict(r.explanation_json or {}),
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ]

    def train_pre_attack_model(self, db: Session, *, notes: str | None = None) -> WarPredictorModelRead:
        rows = db.scalars(select(HistoricalWarAttack).order_by(HistoricalWarAttack.id.asc())).all()
        records = [_attack_orm_to_dict(r) for r in rows]
        ok, reason, counts = self._engine.check_data_sufficiency(records)
        if not ok:
            raise DomainValidationError(reason, details=counts)

        bundle, artifact_path = self._engine.train_and_evaluate(records)
        art = WarPredictorModelArtifact(
            model_version=bundle.model_version,
            mode="pre_attack",
            status="READY",
            algorithm=bundle.algorithm,
            artifact_path=str(artifact_path),
            dataset_rows=bundle.dataset_rows,
            distinct_wars=bundle.distinct_wars,
            positive_rate=bundle.global_three_star_rate,
            feature_names_json=bundle.feature_names,
            forbidden_post_attack_features_json=list(POST_ATTACK_FORBIDDEN_FEATURES),
            metrics_json=bundle.metrics,
            feature_importances_json=bundle.feature_importances,
            notes=notes,
        )
        db.add(art)
        db.commit()
        db.refresh(art)
        return _model_artifact_to_read(art)

    def get_latest_model(self, db: Session) -> WarPredictorModelRead | None:
        row = db.scalar(
            select(WarPredictorModelArtifact).order_by(WarPredictorModelArtifact.id.desc())
        )
        return _model_artifact_to_read(row) if row else None

    def predict_war_attack(
        self,
        db: Session,
        payload: WarAttackPredictionRequest,
    ) -> WarAttackPredictionResponse:
        if payload.mode == "in_attack_live":
            log_row = WarAttackPredictionLog(
                war_id=payload.war_id,
                mode="in_attack_live",
                status="NOT_IMPLEMENTED",
                model_version=None,
                three_star_probability=None,
                confidence_band="NOT_IMPLEMENTED",
                provenance_tag="MISSING_INFORMATION",
                input_features_json=payload.model_dump(),
                explanation_json={"reason": "Mode 2 has no live frame telemetry training dataset."},
            )
            db.add(log_row)
            db.commit()
            return WarAttackPredictionResponse(
                mode="in_attack_live",
                status="NOT_IMPLEMENTED",
                provenance_tag="MISSING_INFORMATION",
                three_star_probability=None,
                three_star_probability_pct=None,
                uncertainty_band="NOT_IMPLEMENTED",
                confidence_note=(
                    "Mode 2 (In-Attack Live Predictor) is NOT IMPLEMENTED. Live raid outcome estimation "
                    "requires labeled live troop/spell deployment frame trajectories not present in this system."
                ),
                forbidden_post_attack_excluded=list(POST_ATTACK_FORBIDDEN_FEATURES),
                limitations=[
                    "Mode 2 intentionally returns NOT_IMPLEMENTED rather than inventing live probabilities."
                ],
            )

        rows = db.scalars(select(HistoricalWarAttack)).all()
        total, distinct_wars, _ = self._dataset_counts(db)
        latest = db.scalar(
            select(WarPredictorModelArtifact).order_by(WarPredictorModelArtifact.id.desc())
        )
        ok, reason, _ = self._engine.check_data_sufficiency([_attack_orm_to_dict(r) for r in rows])

        if latest is None or not latest.artifact_path or not ok:
            msg = reason if not ok else "INSUFFICIENT_DATA: No trained Pre-Attack model artifact found yet; train after ingesting real war data."
            db.add(
                WarAttackPredictionLog(
                    war_id=payload.war_id,
                    mode="pre_attack",
                    status="INSUFFICIENT_DATA",
                    model_version=latest.model_version if latest else None,
                    three_star_probability=None,
                    confidence_band="INSUFFICIENT_DATA",
                    provenance_tag="MISSING_INFORMATION",
                    input_features_json=payload.model_dump(),
                    explanation_json={"reason": msg},
                )
            )
            db.commit()
            return WarAttackPredictionResponse(
                mode="pre_attack",
                status="INSUFFICIENT_DATA",
                provenance_tag="MISSING_INFORMATION",
                three_star_probability=None,
                three_star_probability_pct=None,
                uncertainty_band="INSUFFICIENT_DATA",
                confidence_note=msg,
                model_version=latest.model_version if latest else None,
                dataset_rows=total,
                distinct_wars=distinct_wars,
                forbidden_post_attack_excluded=list(POST_ATTACK_FORBIDDEN_FEATURES),
                limitations=[
                    "Pre-Attack Predictor never guesses ML probabilities without sufficient real historical war records.",
                    f"Requires >= {MIN_WAR_ATTACK_ROWS} real attacks across >= {MIN_DISTINCT_WARS} distinct wars.",
                ],
            )

        try:
            bundle = self._engine.load_bundle(latest.artifact_path)
        except Exception as exc:
            raise NotFoundError("WarPredictorModelArtifactFile", latest.artifact_path) from exc

        req_dict = payload.model_dump()
        pred = self._engine.predict_pre_attack(bundle, req_dict)
        resp = WarAttackPredictionResponse(
            mode="pre_attack",
            status="PREDICTED",
            provenance_tag="DERIVED_RESULT",
            three_star_probability=pred["three_star_probability"],
            three_star_probability_pct=pred["three_star_probability_pct"],
            uncertainty_band=pred["uncertainty_band"],
            confidence_note=pred["confidence_note"],
            model_version=bundle.model_version,
            dataset_rows=bundle.dataset_rows,
            distinct_wars=bundle.distinct_wars,
            attacker_historical_stats=pred["attacker_historical_stats"],
            feature_values_used=pred["feature_values_used"],
            top_feature_importances=pred["top_feature_importances"],
            forbidden_post_attack_excluded=list(POST_ATTACK_FORBIDDEN_FEATURES),
            limitations=[
                "Strict Pre-Attack mode: excludes duration_seconds, destruction_pct, and post-war stars.",
                "Statistical probability complements — and never replaces — OR-Tools war allocation or human scouting.",
            ],
        )
        db.add(
            WarAttackPredictionLog(
                war_id=payload.war_id,
                mode="pre_attack",
                status="PREDICTED",
                model_version=bundle.model_version,
                three_star_probability=pred["three_star_probability"],
                confidence_band=pred["uncertainty_band"],
                provenance_tag="DERIVED_RESULT",
                input_features_json=pred["feature_values_used"],
                explanation_json={"confidence_note": pred["confidence_note"]},
            )
        )
        db.commit()
        return resp
