import uvicorn

from python_simple_api.app import create_app

__all__ = ["create_app", "main"]


def main() -> None:
    uvicorn.run(create_app(), host="127.0.0.1", port=8000)
