from redis.asyncio import Redis

redis = Redis.from_url("redis://localhost:6379", decode_responses=True)


async def user_connected(team_id: int, user_id: int):
    # Increment connection count
    conn_count = await redis.incr(f"presence:user:{user_id}")
    # Add user to team presence
    await redis.sadd(f"presence:team:{team_id}", user_id)
    return conn_count


async def user_disconnected(team_id: int, user_id: int):
    # Decrement connection count
    conn_count = await redis.decr(f"presence:user:{user_id}")
    if conn_count <= 0:
        # Remove from team presence
        await redis.srem(f"presence:team:{team_id}", user_id)
        await redis.delete(f"presence:user:{user_id}")
    return conn_count
