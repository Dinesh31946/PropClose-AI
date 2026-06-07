from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

from app.core.config import Settings
from app.db.repositories.chat_repository import ChatRepository
from app.schemas.chat import ChatRequest
from app.services.chat_service import ChatService
from app.services.profiling_service import ProfilingService


TEST_ORG_ID = "11111111-1111-1111-1111-111111111111"


def test_chat_service_persists_only_new_profile_patch() -> None:
    """Concurrent turns must not rewrite stale profiling keys back into the row."""

    service = ChatService.__new__(ChatService)
    service.settings = MagicMock(rag_similarity_threshold=0.3)
    service.repo = MagicMock()
    service.repo.get_lead.return_value = {
        "id": "lead-1",
        "name": "Asha",
        "profiling_data": {"budget": "80L"},
    }
    service.repo.get_recent_history.return_value = []
    service.repo.merge_lead_profiling_data.return_value = {
        "budget": "80L",
        "timeline": "ready to move",
    }

    real_profiling = ProfilingService(
        Settings(
            supabase_url="x",
            supabase_service_role_key="x",
            openai_api_key="x",
        )
    )
    service.profiling = MagicMock()
    service.profiling.extract_signals.return_value = {"timeline": "ready to move"}
    service.profiling.merge_into_profile.side_effect = real_profiling.merge_into_profile

    request = ChatRequest(
        lead_id="lead-1",
        property_id="",
        interested_in="",
        message="ready to move",
    )
    response = service.handle_chat(request, org_id=TEST_ORG_ID)

    assert response.success is True
    service.repo.merge_lead_profiling_data.assert_called_once_with(
        "lead-1",
        TEST_ORG_ID,
        {"timeline": "ready to move"},
    )


def test_chat_repository_merges_profile_via_rpc() -> None:
    client = _FakeRpcClient({"budget": "80L", "timeline": "ready to move"})
    repo = ChatRepository(client)  # type: ignore[arg-type]

    result = repo.merge_lead_profiling_data(
        "lead-1",
        TEST_ORG_ID,
        {"timeline": "ready to move"},
    )

    assert result == {"budget": "80L", "timeline": "ready to move"}
    assert client.calls == [
        (
            "merge_lead_profiling_data",
            {
                "p_lead_id": "lead-1",
                "p_org_id": TEST_ORG_ID,
                "p_patch": {"timeline": "ready to move"},
            },
        )
    ]


class _FakeResponse:
    def __init__(self, data: Any) -> None:
        self.data = data


class _FakeRpcQuery:
    def __init__(self, data: Any) -> None:
        self._data = data

    def execute(self) -> _FakeResponse:
        return _FakeResponse(self._data)


class _FakeRpcClient:
    def __init__(self, response_data: Any) -> None:
        self.response_data = response_data
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def rpc(self, name: str, args: dict[str, Any]) -> _FakeRpcQuery:
        self.calls.append((name, args))
        return _FakeRpcQuery(self.response_data)
