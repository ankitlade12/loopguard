"""In-memory contract store for the hackathon demo.

Persistence is intentionally simple: a process-local dict keyed by contract_id. Phase 4 also
records the latest ClosureCheckResult per contract so the dashboard can render the audit
receipt without re-running the checker. Phase 5+ extends with a per-contract status
HISTORY (every check ever run) so callers can inspect the full chain-of-custody.
"""

from __future__ import annotations

from datetime import UTC, datetime
from threading import RLock

from pydantic import BaseModel, ConfigDict

from backend.contracts.schema import ClosureCheckResult, HandoffContract, LoopStatus


class ContractEventType:
    CREATED = "created"
    STATUS_CHECKED = "status_checked"
    ESCALATED = "escalated"


class ContractHistoryEvent(BaseModel):
    """A single audit-trail entry for a contract."""

    model_config = ConfigDict(extra="forbid")

    event_type: str
    occurred_at: datetime
    detail: str
    loop_status: LoopStatus | None = None


class InMemoryContractStore:
    """Thread-safe in-memory store for HandoffContracts, latest-status, and audit history."""

    def __init__(self) -> None:
        self._contracts: dict[str, HandoffContract] = {}
        self._latest_status: dict[str, ClosureCheckResult] = {}
        self._escalated: set[str] = set()
        self._history: dict[str, list[ContractHistoryEvent]] = {}
        self._lock = RLock()

    def create(self, contract: HandoffContract) -> str:
        with self._lock:
            self._contracts[contract.contract_id] = contract
            self._history[contract.contract_id] = [
                ContractHistoryEvent(
                    event_type=ContractEventType.CREATED,
                    occurred_at=contract.created_at,
                    detail=(
                        f"Contract created by {contract.created_by_agent} for "
                        f"{contract.patient_id}: {contract.obligation.description}"
                    ),
                )
            ]
            return contract.contract_id

    def get(self, contract_id: str) -> HandoffContract | None:
        with self._lock:
            return self._contracts.get(contract_id)

    def list_all(self) -> list[HandoffContract]:
        with self._lock:
            return list(self._contracts.values())

    def list_by_patient(self, patient_id: str) -> list[HandoffContract]:
        """Return every contract for a given patient_id, ordered by created_at desc."""
        with self._lock:
            matches = [c for c in self._contracts.values() if c.patient_id == patient_id]
            return sorted(matches, key=lambda c: c.created_at, reverse=True)

    def list_open_for_patient(self, patient_id: str) -> list[HandoffContract]:
        """Patient's contracts whose latest status is open_pending / open_risk (or never checked)."""
        with self._lock:
            results: list[HandoffContract] = []
            for contract in self._contracts.values():
                if contract.patient_id != patient_id:
                    continue
                status = self._latest_status.get(contract.contract_id)
                if status is None or status.loop_status != "closed":
                    results.append(contract)
            return sorted(results, key=lambda c: c.created_at, reverse=True)

    def update_status(self, contract_id: str, result: ClosureCheckResult) -> None:
        with self._lock:
            if contract_id not in self._contracts:
                raise KeyError(f"Unknown contract_id: {contract_id}")
            self._latest_status[contract_id] = result
            self._history.setdefault(contract_id, []).append(
                ContractHistoryEvent(
                    event_type=ContractEventType.STATUS_CHECKED,
                    occurred_at=result.checked_at,
                    detail=(
                        f"Closure check returned {result.loop_status} "
                        f"(risk={result.risk_level}, days_open={result.days_open})"
                    ),
                    loop_status=result.loop_status,
                )
            )

    def get_status(self, contract_id: str) -> ClosureCheckResult | None:
        with self._lock:
            return self._latest_status.get(contract_id)

    def mark_escalated(self, contract_id: str) -> None:
        with self._lock:
            if contract_id not in self._contracts:
                raise KeyError(f"Unknown contract_id: {contract_id}")
            already = contract_id in self._escalated
            self._escalated.add(contract_id)
            if not already:
                self._history.setdefault(contract_id, []).append(
                    ContractHistoryEvent(
                        event_type=ContractEventType.ESCALATED,
                        occurred_at=datetime.now(UTC),
                        detail="Contract escalated",
                    )
                )

    def is_escalated(self, contract_id: str) -> bool:
        with self._lock:
            return contract_id in self._escalated

    def get_history(self, contract_id: str) -> list[ContractHistoryEvent]:
        """Full audit trail for a contract: created → checks → escalations, oldest first."""
        with self._lock:
            return list(self._history.get(contract_id, []))

    def clear(self) -> None:
        """Test helper — drop all stored contracts, statuses, escalation flags, and history."""
        with self._lock:
            self._contracts.clear()
            self._latest_status.clear()
            self._escalated.clear()
            self._history.clear()


contract_store = InMemoryContractStore()
"""Module-level singleton used by routes and the demo dashboard."""
