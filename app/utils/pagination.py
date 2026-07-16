"""Helper for constructing paginated response envelopes."""
import math
from typing import Sequence, Type, TypeVar

from pydantic import BaseModel

from app.schemas.common import PaginatedResponse

SchemaType = TypeVar("SchemaType", bound=BaseModel)


def paginate(
    items: Sequence, total: int, page: int, size: int, schema: Type[SchemaType]
) -> PaginatedResponse[SchemaType]:
    pages = math.ceil(total / size) if size else 0
    return PaginatedResponse[schema](
        items=[schema.model_validate(item) for item in items],
        total=total,
        page=page,
        size=size,
        pages=pages,
    )
