from app.domain.services.profile_store import UserProfileStore


def test_profile_store_indexes_and_retrieves_context() -> None:
    store = UserProfileStore.default()
    indexed = store.index(
        cv_text="Python backend engineer with FastAPI and PostgreSQL experience in Zurich.",
        user_metadata={
            "preferred_roles": "backend engineer",
            "location": "Zurich",
            "languages": "English German",
        },
    )

    results = store.retrieve(
        profile_key=indexed["profile_key"],
        query="backend engineer zurich postgres",
        limit=2,
    )

    assert indexed["profile_key"]
    assert indexed["collection_name"]
    assert results
    assert any("backend engineer" in item["content"].lower() or "zurich" in item["content"].lower() for item in results)
