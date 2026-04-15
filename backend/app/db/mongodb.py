from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from app.core.config import settings


class MongoDB:
    client: AsyncIOMotorClient | None = None
    db: AsyncIOMotorDatabase | None = None


mongo = MongoDB()


async def connect_db() -> None:
    mongo.client = AsyncIOMotorClient(settings.MONGODB_URL)
    mongo.db = mongo.client[settings.MONGODB_DB_NAME]
    # Verify connection
    await mongo.client.admin.command("ping")


async def close_db() -> None:
    if mongo.client:
        mongo.client.close()


def get_db() -> AsyncIOMotorDatabase:
    if mongo.db is None:
        raise RuntimeError("Database not initialized. Call connect_db() first.")
    return mongo.db
