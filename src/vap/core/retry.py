from tenacity import RetryCallState, retry, retry_if_exception, stop_after_attempt, wait_random_exponential

from vap.core.errors import is_transient

DB_ATTEMPTS = 3


async def _reset_session(state: RetryCallState) -> None:
    # a failed statement poisons the session's transaction; start clean before the next attempt
    await state.args[0].rollback()


# Only for reads and idempotent writes whose first argument is the AsyncSession.
db_retry = retry(
    retry=retry_if_exception(is_transient),
    stop=stop_after_attempt(DB_ATTEMPTS),
    wait=wait_random_exponential(multiplier=0.5, max=4),
    before_sleep=_reset_session,
    reraise=True,
)
