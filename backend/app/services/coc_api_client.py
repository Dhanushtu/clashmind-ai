"""Backend-only Official Clash of Clans API client and war-attack normalizer.

Reads `CLASH_OF_CLANS_API_TOKEN` exclusively from backend Settings (never exposed to browser clients).
Supports `/clans/{clanTag}`, `/clans/{clanTag}/currentwar`, and `/clans/{clanTag}/members`.
Handles HTTP 403 (invalid IP/token or private war log), 404, 429 rate-limit, and transport errors cleanly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import ClashMindError, DomainValidationError


def encode_clan_tag(tag: str) -> str:
    """Normalize a Clash of Clans tag (`#2PP` -> `%232PP`) for URL path segments."""
    cleaned = tag.strip().upper()
    if not cleaned:
        raise DomainValidationError("Clan tag must not be empty.")
    if not cleaned.startswith("#"):
        cleaned = f"#{cleaned}"
    return quote(cleaned, safe="")


def normalize_clan_tag(tag: str) -> str:
    cleaned = tag.strip().upper()
    return cleaned if cleaned.startswith("#") else f"#{cleaned}"


@dataclass(frozen=True)
class CocApiFetchOutcome:
    clan_tag: str
    endpoint: str
    http_status: int
    payload: dict[str, Any]


class ClashOfClansApiClient:
    """HTTP client for official Supercell Clash of Clans API (`v1`)."""

    def __init__(
        self,
        *,
        settings: Settings | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._transport = transport

    def is_configured(self) -> bool:
        return bool((self._settings.clash_of_clans_api_token or "").strip())

    def _get_json(self, endpoint_path: str, clan_tag: str) -> CocApiFetchOutcome:
        token = (self._settings.clash_of_clans_api_token or "").strip()
        if not token:
            raise DomainValidationError(
                "CLASH_OF_CLANS_API_TOKEN is not configured in backend environment. "
                "Cannot query official Clash of Clans API without server-side API credentials."
            )

        base_url = self._settings.coc_api_base_url.rstrip("/")
        url = f"{base_url}{endpoint_path}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        }

        try:
            with httpx.Client(
                timeout=self._settings.coc_api_timeout_seconds,
                transport=self._transport,
            ) as client:
                resp = client.get(url, headers=headers)
        except httpx.RequestError as exc:
            raise ClashMindError(
                f"Official Clash of Clans API request failed: {exc}",
                code="COC_API_NETWORK_ERROR",
                status_code=502,
            ) from exc

        try:
            data = resp.json() if resp.content else {}
        except ValueError:
            data = {"raw_text": resp.text[:400]}

        if resp.status_code == 403:
            reason = data.get("reason") or data.get("message") or "accessDenied"
            raise ClashMindError(
                f"Clash of Clans API rejected request with 403 ({reason}). "
                "Verify API key IP allowlist or whether clan war log is public.",
                code="COC_API_FORBIDDEN",
                status_code=502,
                details={"http_status": 403, "clan_tag": clan_tag, "api_reason": reason},
            )
        if resp.status_code == 404:
            raise ClashMindError(
                f"Clash of Clans API returned 404 (not found) for {clan_tag}.",
                code="COC_API_NOT_FOUND",
                status_code=404,
                details={"http_status": 404, "clan_tag": clan_tag},
            )
        if resp.status_code == 429:
            raise ClashMindError(
                "Clash of Clans API rate limit exceeded (HTTP 429). Retry shortly.",
                code="COC_API_RATE_LIMITED",
                status_code=429,
                details={"http_status": 429, "clan_tag": clan_tag},
            )
        if resp.status_code >= 400:
            raise ClashMindError(
                f"Clash of Clans API returned HTTP {resp.status_code}.",
                code="COC_API_UPSTREAM_ERROR",
                status_code=502,
                details={"http_status": resp.status_code, "payload": data},
            )

        return CocApiFetchOutcome(
            clan_tag=normalize_clan_tag(clan_tag),
            endpoint=endpoint_path,
            http_status=resp.status_code,
            payload=data if isinstance(data, dict) else {"items": data},
        )

    def fetch_clan(self, clan_tag: str) -> CocApiFetchOutcome:
        encoded = encode_clan_tag(clan_tag)
        return self._get_json(f"/clans/{encoded}", clan_tag)

    def fetch_members(self, clan_tag: str) -> CocApiFetchOutcome:
        encoded = encode_clan_tag(clan_tag)
        return self._get_json(f"/clans/{encoded}/members", clan_tag)

    def fetch_current_war(self, clan_tag: str) -> CocApiFetchOutcome:
        encoded = encode_clan_tag(clan_tag)
        return self._get_json(f"/clans/{encoded}/currentwar", clan_tag)

    @staticmethod
    def build_war_key(war_payload: dict[str, Any]) -> str:
        """Construct deterministic canonical war identifier preventing duplicate ingestion."""
        clan_tag = normalize_clan_tag(str((war_payload.get("clan") or {}).get("tag") or "#UNKNOWN"))
        opp_tag = normalize_clan_tag(str((war_payload.get("opponent") or {}).get("tag") or "#UNKNOWN"))
        pair = sorted([clan_tag, opp_tag])
        prep_ts = str(war_payload.get("preparationStartTime") or war_payload.get("startTime") or "unknown_time")
        return f"{pair[0]}__{pair[1]}__{prep_ts}"

    @classmethod
    def extract_war_attacks(
        cls,
        war_payload: dict[str, Any],
        *,
        member_meta_by_tag: dict[str, dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        """Normalize real clan & opponent attacks from a `/currentwar` payload with strict cleanup history."""
        state = str(war_payload.get("state") or "unknown")
        if state == "notInWar":
            return []

        war_key = cls.build_war_key(war_payload)
        war_size = int(war_payload.get("teamSize") or 15)
        attacks_per_member = int(war_payload.get("attacksPerMember") or 2)
        clan_info = dict(war_payload.get("clan") or {})
        opp_info = dict(war_payload.get("opponent") or {})
        meta_lookup = member_meta_by_tag or {}

        roster_by_tag: dict[str, dict[str, Any]] = {}
        side_events: list[tuple[str, str, dict[str, Any], dict[str, Any]]] = []

        for side_clan, other_clan in ((clan_info, opp_info), (opp_info, clan_info)):
            c_tag = normalize_clan_tag(str(side_clan.get("tag") or "#UNKNOWN"))
            o_tag = normalize_clan_tag(str(other_clan.get("tag") or "#UNKNOWN"))
            for m in side_clan.get("members") or []:
                m_tag = str(m.get("tag") or "").upper()
                if m_tag:
                    roster_by_tag[m_tag] = m
                for atk in m.get("attacks") or []:
                    side_events.append((c_tag, o_tag, m, atk))

        # Sort strictly by war-wide `order` so cleanup flags only see attacks occurring BEFORE current attack
        side_events.sort(key=lambda item: int(item[3].get("order") or 0))

        prior_best_stars: dict[str, int] = {}
        prior_best_dest: dict[str, float] = {}
        prior_hits_on_defender: dict[str, int] = {}

        extracted: list[dict[str, Any]] = []
        for c_tag, o_tag, attacker_member, atk in side_events:
            att_tag = normalize_clan_tag(str(atk.get("attackerTag") or attacker_member.get("tag") or ""))
            def_tag = normalize_clan_tag(str(atk.get("defenderTag") or ""))
            if not att_tag or not def_tag:
                continue

            att_rec = roster_by_tag.get(att_tag, attacker_member)
            def_rec = roster_by_tag.get(def_tag, {})
            meta_rec = meta_lookup.get(att_tag, {})

            order = int(atk.get("order") or 0)
            stars = int(atk.get("stars") or 0)
            dest = float(atk.get("destructionPercentage") or 0.0)
            duration = atk.get("duration")

            prev_hits = prior_hits_on_defender.get(def_tag, 0)
            prev_stars = prior_best_stars.get(def_tag, 0)
            prev_dest = prior_best_dest.get(def_tag, 0.0)

            extracted.append(
                {
                    "war_key": war_key,
                    "source": "coc_official_api",
                    "clan_tag": c_tag,
                    "opponent_tag": o_tag,
                    "war_state": state,
                    "war_size": war_size,
                    "attacks_per_member": attacks_per_member,
                    "attacker_tag": att_tag,
                    "attacker_name": str(att_rec.get("name") or meta_rec.get("name") or att_tag),
                    "attacker_th": int(att_rec.get("townhallLevel") or meta_rec.get("townHallLevel") or 12),
                    "attacker_map_pos": int(att_rec.get("mapPosition") or 1),
                    "attacker_hero_sum": None,
                    "attacker_exp_level": meta_rec.get("expLevel"),
                    "defender_tag": def_tag,
                    "defender_name": str(def_rec.get("name") or def_tag),
                    "defender_th": int(def_rec.get("townhallLevel") or 12),
                    "defender_map_pos": int(def_rec.get("mapPosition") or 1),
                    "defender_hero_sum": None,
                    "attack_order": order,
                    "is_cleanup_attempt": prev_hits > 0,
                    "prior_best_stars_on_defender": prev_stars,
                    "prior_best_destruction_on_defender": round(prev_dest, 2),
                    "stars": stars,
                    "destruction_pct": round(dest, 2),
                    "duration_seconds": int(duration) if duration is not None else None,
                }
            )

            prior_hits_on_defender[def_tag] = prev_hits + 1
            prior_best_stars[def_tag] = max(prev_stars, stars)
            prior_best_dest[def_tag] = max(prev_dest, dest)

        return extracted
