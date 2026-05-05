"""In-memory contract store for the hackathon demo.

Persistence is intentionally simple: a process-local dict keyed by contract_id. Phase 4 also
records the latest ClosureCheckResult per contract so the dashboard can render the audit
receipt without re-running the checker.
"""

from __future__ import annotations

from threading import RLock

from backend.contracts.schema import ClosureCheckResult, HandoffContract


class InMemoryContractStore:
    """Thread-safe in-memory store for HandoffContracts and their latest closure results."""

    def __init__(self) -> None:
        self._contracts: dict[str, HandoffContract] = {}
        self._latest_status: dict[str, ClosureCheckResult] = {}
        self._escalated: set[str] = set()
        self._lock = RLock()

    def create(self, contract: HandoffContract) -> str:
        with self._lock:
            self._contracts[contract.contract_id] = contract
            return contract.contract_id

    def get(self, contract_id: str) -> HandoffContract | None:
        with self._lock:
            return self._contracts.get(contract_id)

    def list_all(self) -> list[HandoffContract]:
        with self._lock:
            return list(self._contracts.values())

    def update_status(self, contract_id: str, result: ClosureCheckResult) -> None:
        with self._lock:
            if contract_id not in self._contracts:
                raise KeyError(f"Unknown contract_id: {contract_id}")
            self._latest_status[contract_id] = result

    def get_status(self, contract_id: str) -> ClosureCheckResult | None:
        with self._lock:
            return self._latest_status.get(contract_id)

    def mark_escalated(self, contract_id: str) -> None:
        with self._lock:
            if contract_id not in self._contracts:
                raise KeyError(f"Unknown contract_id: {contract_id}")
            self._escalated.add(contract_id)

    def is_escalated(self, contract_id: str) -> bool:
        with self._lock:
            return contract_id in self._escalated

    def clear(self) -> None:
        """Test helper — drop all stored contracts, statuses, and escalation flags."""
        with self._lock:
            self._contracts.clear()
            self._latest_status.clear()
            self._escalated.clear()


contract_store = InMemoryContractStore()
"""Module-level singleton used by routes and the demo dashboard."""
