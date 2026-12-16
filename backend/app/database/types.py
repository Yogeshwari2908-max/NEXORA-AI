from typing import Any, Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy.types import JSON, TypeDecorator


class EmbeddingVector(TypeDecorator):
    """Cross-dialect embedding column: native pgvector on PostgreSQL, JSON array on SQLite."""

    impl = JSON
    cache_ok = True

    def __init__(self, dim: int = 384) -> None:
        super().__init__()
        self.dim = dim

    def load_dialect_impl(self, dialect: Any) -> Any:
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Vector(self.dim))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value: Optional[Any], dialect: Any) -> Optional[list[float]]:
        if value is None:
            return None
        if hasattr(value, "tolist"):
            return [float(x) for x in value.tolist()]
        return [float(x) for x in value]

    def process_result_value(self, value: Optional[Any], dialect: Any) -> Optional[list[float]]:
        if value is None:
            return None
        return [float(x) for x in value]
