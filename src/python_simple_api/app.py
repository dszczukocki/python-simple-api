"""Bookstore REST API. All data lives in memory and is lost on restart."""

import os
import secrets
from collections.abc import Callable
from itertools import count
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from pydantic import BaseModel, ConfigDict, Field

BOOKS = {
    1: ("Clean Code", "Robert C. Martin"),
    2: ("The Pragmatic Programmer", "David Thomas, Andrew Hunt"),
    3: ("Design Patterns", "Erich Gamma, Richard Helm, Ralph Johnson, John Vlissides"),
    4: ("Designing Data-Intensive Applications", "Martin Kleppmann"),
    5: ("Refactoring", "Martin Fowler"),
}


class ReviewIn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    author: str = Field(min_length=1, max_length=50)
    comment: str = Field(min_length=1, max_length=1000)
    rating: int = Field(ge=1, le=5)


class Review(ReviewIn):
    id: int


class Book(BaseModel):
    id: int
    title: str
    author: str
    average_rating: float | None
    review_count: int


security = HTTPBasic()


def required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Environment variable {name} must be set")
    return value


def admin_guard(username: str, password: str) -> Callable[[HTTPBasicCredentials], None]:
    def require_admin(
        credentials: Annotated[HTTPBasicCredentials, Depends(security)],
    ) -> None:
        # Evaluate both comparisons so timing does not reveal which one failed
        username_ok = secrets.compare_digest(
            credentials.username.encode(), username.encode()
        )
        password_ok = secrets.compare_digest(
            credentials.password.encode(), password.encode()
        )
        if not (username_ok and password_ok):
            raise HTTPException(
                status.HTTP_401_UNAUTHORIZED,
                "Invalid credentials",
                headers={"WWW-Authenticate": "Basic"},
            )

    return require_admin


def create_app() -> FastAPI:
    require_admin = admin_guard(
        required_env("ADMIN_USERNAME"), required_env("ADMIN_PASSWORD")
    )
    app = FastAPI(title="Bookstore API")
    reviews: dict[int, dict[int, Review]] = {book_id: {} for book_id in BOOKS}
    review_ids = count(1)

    # Endpoints are async so they all run on the event loop thread,
    # which makes access to the shared dicts safe without locks.

    def book_reviews(book_id: int) -> dict[int, Review]:
        if book_id not in reviews:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Book not found")
        return reviews[book_id]

    def check_review(book_id: int, review_id: int) -> dict[int, Review]:
        found = book_reviews(book_id)
        if review_id not in found:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Review not found")
        return found

    def to_book(book_id: int) -> Book:
        ratings = [review.rating for review in book_reviews(book_id).values()]
        title, author = BOOKS[book_id]
        return Book(
            id=book_id,
            title=title,
            author=author,
            average_rating=round(sum(ratings) / len(ratings), 2) if ratings else None,
            review_count=len(ratings),
        )

    @app.get("/books")
    async def list_books() -> list[Book]:
        return [to_book(book_id) for book_id in BOOKS]

    @app.get("/books/{book_id}")
    async def get_book(book_id: int) -> Book:
        return to_book(book_id)

    @app.get("/books/{book_id}/reviews")
    async def list_reviews(book_id: int) -> list[Review]:
        return list(book_reviews(book_id).values())

    @app.post("/books/{book_id}/reviews", status_code=status.HTTP_201_CREATED)
    async def add_review(book_id: int, body: ReviewIn) -> Review:
        found = book_reviews(book_id)
        review = Review(id=next(review_ids), **body.model_dump())
        found[review.id] = review
        return review

    @app.put(
        "/books/{book_id}/reviews/{review_id}",
        dependencies=[Depends(require_admin)],
    )
    async def update_review(book_id: int, review_id: int, body: ReviewIn) -> Review:
        found = check_review(book_id, review_id)
        found[review_id] = Review(id=review_id, **body.model_dump())
        return found[review_id]

    @app.delete(
        "/books/{book_id}/reviews/{review_id}",
        status_code=status.HTTP_204_NO_CONTENT,
        dependencies=[Depends(require_admin)],
    )
    async def delete_review(book_id: int, review_id: int) -> None:
        del check_review(book_id, review_id)[review_id]

    return app
