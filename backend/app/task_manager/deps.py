from arq.connections import ArqRedis
from fastapi import Request


def get_arq(request: Request) -> ArqRedis:
    """The arq pool created in the app lifespan."""
    return request.app.state.arq
