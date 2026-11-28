import uuid
from abc import ABC, abstractmethod

from app.modules.catalog.dtos.product import (
    CreateProductCommand,
    CreateProductResult,
)


class AbstractProductService(ABC):
    @abstractmethod
    async def create(
        self,
        payload: CreateProductCommand,
        *,
        created_by: uuid.UUID | None = None,
    ) -> CreateProductResult:
        raise NotImplementedError
