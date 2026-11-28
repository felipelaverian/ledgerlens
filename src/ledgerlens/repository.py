"""Where processed documents are stored: DynamoDB in AWS, memory for local runs and tests."""

from __future__ import annotations

from typing import Protocol

from .models import Document


class Repository(Protocol):
    def save(self, doc: Document) -> None: ...
    def exists(self, key: str) -> bool: ...
    def all(self) -> list[dict]: ...


class InMemoryRepository:
    def __init__(self) -> None:
        self.items: dict[str, dict] = {}

    def save(self, doc: Document) -> None:
        self.items[doc.storage_key] = doc.to_dict()

    def exists(self, key: str) -> bool:
        return key in self.items

    def all(self) -> list[dict]:
        return list(self.items.values())


class DynamoDBRepository:
    def __init__(self, table_name: str, resource=None):
        if resource is None:
            import boto3  # deferred import

            resource = boto3.resource("dynamodb")
        self._table = resource.Table(table_name)

    def save(self, doc: Document) -> None:
        self._table.put_item(Item=doc.to_dict())  # to_dict() includes the "id" key

    def exists(self, key: str) -> bool:
        return "Item" in self._table.get_item(Key={"id": key}, ProjectionExpression="id")

    def all(self) -> list[dict]:
        response = self._table.scan()
        items = response["Items"]
        while "LastEvaluatedKey" in response:
            response = self._table.scan(ExclusiveStartKey=response["LastEvaluatedKey"])
            items.extend(response["Items"])
        return items
