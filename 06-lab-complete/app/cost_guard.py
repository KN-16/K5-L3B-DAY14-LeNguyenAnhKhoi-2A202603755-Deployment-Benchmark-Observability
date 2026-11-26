"""
Cost guard (tiêu chí 8).

Yêu cầu:
  • Cộng dồn chi phí LLM (tính theo token) vào Redis
  • Tổng chi phí vượt DAILY_BUDGET_USD (hoặc MONTHLY_BUDGET_USD) → HTTP 402
"""

from datetime import datetime, timezone

from fastapi import HTTPException

from app.config import settings
from app.redis_client import r

NANODOLLARS_PER_USD = 1_000_000_000
# Giá USD / 1K tokens (tham khảo gpt-4o-mini)
INPUT_NANODOLLARS_PER_TOKEN = 150
OUTPUT_NANODOLLARS_PER_TOKEN = 600
COST_TTL_SECONDS = 40 * 24 * 60 * 60

RECORD_SCRIPT = """
local spent = tonumber(redis.call('GET', KEYS[1]) or '0')
local cost = tonumber(ARGV[1])
if spent + cost > tonumber(ARGV[2]) then return 0 end
redis.call('INCRBY', KEYS[1], ARGV[1])
redis.call('EXPIRE', KEYS[1], ARGV[3], 'NX')
return 1
"""


def budget_key() -> str:
    return datetime.now(timezone.utc).strftime("day14:cost:%Y-%m")


def budget_limit() -> int:
    return int(settings.monthly_budget_usd * NANODOLLARS_PER_USD)


def check_budget() -> None:
    """Gọi TRƯỚC khi gọi LLM. Hết budget → raise HTTPException(status_code=402)."""
    if int(r.get(budget_key()) or 0) >= budget_limit():
        raise HTTPException(status_code=402, detail="Monthly budget exhausted")


def record_cost(input_tokens: int, output_tokens: int) -> float:
    """Gọi SAU khi gọi LLM. Cộng chi phí của request vào tổng, trả về chi phí request."""
    cost = input_tokens * INPUT_NANODOLLARS_PER_TOKEN + output_tokens * OUTPUT_NANODOLLARS_PER_TOKEN
    if not r.eval(RECORD_SCRIPT, 1, budget_key(), cost, budget_limit(), COST_TTL_SECONDS):
        raise HTTPException(status_code=402, detail="Monthly budget exhausted")
    return cost / NANODOLLARS_PER_USD
