from tools import get_queue_status, schedule_backfill
import asyncio

res3 = asyncio.run(get_queue_status().__call__('backfill'))

res1 = asyncio.run(schedule_backfill().__call__('backfill', 'ingestion-job-5c0a10ee-57a0-5cec-b36e-5e8c5039c6b6', 'backfill'))

res2 = asyncio.run(get_queue_status().__call__('backfill'))

print(res3, res1, res2)