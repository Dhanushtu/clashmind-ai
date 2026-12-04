"""Similar-Base Shape Retrieval via Hungarian Matching & Procrustes Analysis.

Implements Town-Hall-anchored relative coordinate normalization, bipartite Hungarian
assignment (`scipy.optimize.linear_sum_assignment`), and Procrustes shape disparity
(`scipy.spatial.procrustes`), attributed to `JawadAhmadKhan04/COC` (Apache License 2.0).

Honesty notes:
- Uses `models/coc_base_rec_reference_coords.json` (205 TH-relative reference layouts).
- Original base reference PNGs are NOT distributed in `JawadAhmadKhan04/COC`, so results return
  coordinate disparity metrics, matched building count, and upstream reference metadata cleanly
  without claiming or fabricating base image thumbnails.
- If Town Hall anchor is missing or fewer than 3 detections exist, returns an explicit status
  (`AWAITING_TOWN_HALL_ANCHOR` or `INSUFFICIENT_DETECTIONS`) rather than inventing matches.
"""

from __future__ import annotations

import json
import math
from collections import defaultdict
from pathlib import Path
from typing import Any, Sequence

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial import procrustes

DEFAULT_REFERENCE_COORDS_PATH = (
    Path(__file__).resolve().parent.parent.parent
    / "models"
    / "coc_base_rec_reference_coords.json"
)

# Reverse mapping from ClashMind building_class -> JawadAhmadKhan04/COC class ID key (`id_0`..`id_14`)
_CLASS_TO_COC_REF_ID: dict[str, str] = {
    "air_defense": "id_0",
    "archer_tower": "id_1",
    "bomb_tower": "id_2",
    "cannon": "id_3",
    "clan_castle": "id_4",
    "eagle_artillery": "id_5",
    "inferno_tower": "id_6",
    "mortar": "id_8",
    "air_sweeper": "id_10",
    "town_hall": "id_11",
    "wizard_tower": "id_13",
    "x_bow": "id_14",
}


class SimilarBaseProcrustesMatcher:
    """Finds structurally similar Clash of Clans layouts using Hungarian + Procrustes shape matching."""

    def __init__(self, reference_path: Path | None = None) -> None:
        self._ref_path = reference_path or DEFAULT_REFERENCE_COORDS_PATH
        self._reference_db: dict[str, Any] | None = None

    def _load_db(self) -> dict[str, Any]:
        if self._reference_db is not None:
            return self._reference_db
        if not self._ref_path.exists():
            self._reference_db = {}
            return self._reference_db
        self._reference_db = json.loads(self._ref_path.read_text(encoding="utf-8"))
        return self._reference_db

    @staticmethod
    def build_th_relative_points(
        detections: Sequence[dict[str, Any]],
    ) -> tuple[bool, list[tuple[str, float, float]]]:
        """Extract `(ref_class_key, th_rel_x, th_rel_y)` anchored at Town Hall."""
        th = next(
            (d for d in detections if str(d.get("building_class", "")).lower() == "town_hall"),
            None,
        )
        if th is None:
            return False, []
        ref_x = float(th.get("center_x", 0.5))
        ref_y = float(th.get("center_y", 0.5))

        points: list[tuple[str, float, float]] = []
        for det in detections:
            b_cls = str(det.get("building_class", "")).lower()
            if b_cls == "town_hall":
                continue
            ref_id = _CLASS_TO_COC_REF_ID.get(b_cls)
            if not ref_id:
                continue
            points.append(
                (
                    ref_id,
                    round(ref_x - float(det.get("center_x", 0.5)), 6),
                    round(ref_y - float(det.get("center_y", 0.5)), 6),
                )
            )
        return True, points

    @staticmethod
    def _match_and_score(
        query_pts: list[tuple[str, float, float]],
        ref_coords: dict[str, list[dict[str, float]]],
        *,
        k_decay: float = 10.0,
    ) -> tuple[float, float, int] | None:
        q_by_cls: dict[str, list[tuple[float, float]]] = defaultdict(list)
        for cls_k, x, y in query_pts:
            q_by_cls[cls_k].append((x, y))

        matched_q: list[tuple[float, float]] = []
        matched_r: list[tuple[float, float]] = []
        for cls_k, pts_q_list in q_by_cls.items():
            pts_r_raw = ref_coords.get(cls_k) or []
            if not pts_r_raw:
                continue
            pts_q = np.array(pts_q_list, dtype=float)
            pts_r = np.array([[float(p["x"]), float(p["y"])] for p in pts_r_raw], dtype=float)
            cost = np.linalg.norm(pts_q[:, None, :] - pts_r[None, :, :], axis=2)
            row_ind, col_ind = linear_sum_assignment(cost)
            for ri, ci in zip(row_ind, col_ind):
                matched_q.append((float(pts_q[ri][0]), float(pts_q[ri][1])))
                matched_r.append((float(pts_r[ci][0]), float(pts_r[ci][1])))

        if len(matched_q) < 3:
            return None

        arr1 = np.array(matched_q, dtype=float)
        arr2 = np.array(matched_r, dtype=float)
        try:
            _, _, disparity = procrustes(arr1, arr2)
        except ValueError:
            # Degenerate zero-variance point cloud
            return None

        sim = float(math.exp(-k_decay * float(disparity)))
        return float(disparity), sim, len(matched_q)

    def find_similar_bases(
        self,
        detections: Sequence[dict[str, Any]],
        *,
        top_k: int = 5,
    ) -> dict[str, Any]:
        """Match query detections against Apache-2.0 205-layout reference coordinate index."""
        db = self._load_db()
        if not db:
            return {
                "status": "AWAITING_REFERENCE_DATASET",
                "dataset_provenance": "JawadAhmadKhan04/COC coordinate_analysis.json not found locally.",
                "reference_count": 0,
                "matches": [],
                "limitations": [
                    "No base coordinate reference database is present; add a valid JSON reference index to enable retrieval."
                ],
            }

        has_th, query_pts = self.build_th_relative_points(detections)
        if not has_th:
            return {
                "status": "AWAITING_TOWN_HALL_ANCHOR",
                "dataset_provenance": "JawadAhmadKhan04/COC coordinate_analysis.json (Apache-2.0, 205 layouts)",
                "reference_count": len(db),
                "matches": [],
                "limitations": [
                    "Confirm or label a Town Hall detection on Screen 2 to anchor TH-relative defense coordinates."
                ],
            }
        if len(query_pts) < 3:
            return {
                "status": "INSUFFICIENT_DETECTIONS",
                "dataset_provenance": "JawadAhmadKhan04/COC coordinate_analysis.json (Apache-2.0, 205 layouts)",
                "reference_count": len(db),
                "matches": [],
                "limitations": [
                    f"Need at least 3 TH12-compatible mapped defenses alongside Town Hall (found {len(query_pts)})."
                ],
            }

        scored: list[dict[str, Any]] = []
        for ref_key, entry in db.items():
            coords = entry.get("coordinates") or {}
            res = self._match_and_score(query_pts, coords)
            if res is None:
                continue
            disparity, similarity, matched_cnt = res
            yt = entry.get("youtube_link")
            scored.append(
                {
                    "reference_id": ref_key,
                    "disparity": round(disparity, 6),
                    "similarity_score": round(similarity, 4),
                    "matched_defenses_count": matched_cnt,
                    "query_mappable_count": len(query_pts),
                    "total_reference_objects": int(entry.get("total_objects") or 0),
                    "youtube_link": yt if yt and str(yt).strip() != "-" else None,
                }
            )

        scored.sort(key=lambda m: (m["disparity"], -m["matched_defenses_count"]))
        return {
            "status": "MATCHED" if scored else "NO_MATCHING_COORDINATES",
            "dataset_provenance": (
                "JawadAhmadKhan04/COC data/analysis/coordinate_analysis.json (Apache-2.0, 205 TH12-era entries)"
            ),
            "reference_count": len(db),
            "query_mappable_count": len(query_pts),
            "matches": scored[:top_k],
            "limitations": [
                "Reference coordinate index contains TH12-era coordinate signatures only; source training PNGs are not redistributed upstream.",
                "Similarity reflects geometric building alignment (Hungarian + Procrustes) and is advisory only.",
            ],
        }
