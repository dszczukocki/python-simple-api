import pytest
from fastapi.testclient import TestClient

from python_simple_api import create_app

ADMIN = ("testadmin", "testpass")
REVIEW = {"author": "Ann", "comment": "Great", "rating": 5}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ADMIN_USERNAME", ADMIN[0])
    monkeypatch.setenv("ADMIN_PASSWORD", ADMIN[1])
    return TestClient(create_app())


def test_lists_five_books(client):
    books = client.get("/books").json()

    assert len(books) == 5
    assert books[0]["average_rating"] is None


def test_reviews_update_average_rating(client):
    client.post("/books/1/reviews", json=REVIEW)
    client.post("/books/1/reviews", json=REVIEW | {"rating": 2})

    book = client.get("/books/1").json()

    assert book["average_rating"] == 3.5
    assert book["review_count"] == 2


@pytest.mark.parametrize("bad", [{"rating": 0}, {"rating": 6}, {"comment": "  "}])
def test_rejects_invalid_review(client, bad):
    assert client.post("/books/1/reviews", json=REVIEW | bad).status_code == 422


def test_unknown_book_and_review(client):
    assert client.get("/books/99").status_code == 404
    assert client.post("/books/99/reviews", json=REVIEW).status_code == 404
    assert client.delete("/books/1/reviews/99", auth=ADMIN).status_code == 404


@pytest.mark.parametrize("auth", [None, ("testadmin", "wrong"), ("x", "testpass")])
def test_modify_and_delete_require_admin(client, auth):
    client.post("/books/1/reviews", json=REVIEW)

    assert client.put("/books/1/reviews/1", json=REVIEW, auth=auth).status_code == 401
    assert client.delete("/books/1/reviews/1", auth=auth).status_code == 401


def test_admin_modifies_and_deletes(client):
    client.post("/books/1/reviews", json=REVIEW)

    updated = client.put(
        "/books/1/reviews/1", json=REVIEW | {"comment": "Edited"}, auth=ADMIN
    )

    assert updated.json()["comment"] == "Edited"
    assert client.delete("/books/1/reviews/1", auth=ADMIN).status_code == 204
    assert client.get("/books/1/reviews").json() == []


@pytest.mark.parametrize("name", ["ADMIN_USERNAME", "ADMIN_PASSWORD"])
def test_refuses_to_start_without_credentials(monkeypatch, name):
    monkeypatch.setenv("ADMIN_USERNAME", ADMIN[0])
    monkeypatch.setenv("ADMIN_PASSWORD", ADMIN[1])
    monkeypatch.delenv(name)

    with pytest.raises(RuntimeError, match=name):
        create_app()
