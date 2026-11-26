from pathlib import Path

import pytest

from src import instagram_api as ig


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("IG_USER_ID", "123")
    monkeypatch.setenv("IG_ACCESS_TOKEN", "tok")
    monkeypatch.setenv("GITHUB_REPOSITORY", "me/repo")
    monkeypatch.setenv("GITHUB_REF_NAME", "main")
    monkeypatch.setattr(ig, "_poll_until_200", lambda url, max_wait=120: True)
    monkeypatch.setattr(ig, "_poll_container_status", lambda *a, **k: True)
    monkeypatch.setattr(ig, "_get_permalink", lambda mid: f"https://instagram.com/p/{mid}")


def _img(name):
    return ig.Path(ig.__file__).resolve().parent.parent / "assets" / "generated" / name


def test_single_post_flow(env, monkeypatch):
    calls = []

    def fake_post(endpoint, params, **kw):
        calls.append((endpoint, dict(params)))
        return {"id": "C1"} if endpoint.endswith("/media") else {"id": "M1"}

    monkeypatch.setattr(ig, "_api_post", fake_post)
    res = ig.publish_post([_img("a.jpg")], "cap", "alt", first_comment="#x")
    assert res == {"media_id": "M1", "permalink": "https://instagram.com/p/M1", "is_carousel": False}
    assert calls[0][0] == "123/media" and calls[0][1]["image_url"].startswith(
        "https://raw.githubusercontent.com/me/repo/main/assets/generated/")
    assert calls[1] == ("123/media_publish", {"creation_id": "C1"})
    assert calls[2][0] == "M1/comments"


def test_carousel_flow_creates_children_then_parent(env, monkeypatch):
    seq = iter(["K1", "K2", "K3", "PARENT", "M9"])
    calls = []

    def fake_post(endpoint, params, **kw):
        calls.append((endpoint, dict(params)))
        return {"id": next(seq)}

    monkeypatch.setattr(ig, "_api_post", fake_post)
    res = ig.publish_post([_img(f"{i}.jpg") for i in range(3)], "cap", "alt")
    assert res["is_carousel"] and res["media_id"] == "M9"
    assert [c[1].get("is_carousel_item") for c in calls[:3]] == ["true"] * 3
    assert calls[3][1]["media_type"] == "CAROUSEL" and calls[3][1]["children"] == "K1,K2,K3"


def test_first_comment_failure_is_silent(env, monkeypatch):
    def fake_post(endpoint, params, **kw):
        if endpoint.endswith("/comments"):
            raise RuntimeError("no permission")
        return {"id": "X"}

    monkeypatch.setattr(ig, "_api_post", fake_post)
    assert ig.publish_post([_img("a.jpg")], "c", "a", first_comment="hi")["media_id"] == "X"


def test_missing_credentials_raise(monkeypatch):
    monkeypatch.delenv("IG_USER_ID", raising=False)
    monkeypatch.delenv("IG_ACCESS_TOKEN", raising=False)
    with pytest.raises(EnvironmentError):
        ig.publish_post([Path("x.jpg")], "c", "a")


def test_failed_container_raises(env, monkeypatch):
    monkeypatch.setattr(ig, "_api_post", lambda e, p, **k: {"id": "C"})
    monkeypatch.setattr(ig, "_poll_container_status", lambda *a, **k: False)
    with pytest.raises(RuntimeError):
        ig.publish_post([_img("a.jpg")], "c", "a")


def test_dry_run_never_calls_api(env, monkeypatch):
    monkeypatch.setattr(ig, "_api_post", lambda *a, **k: pytest.fail("API called"))
    assert ig.publish_post([_img("a.jpg")], "c", "a", dry_run=True)["media_id"] == "DRY_RUN"
