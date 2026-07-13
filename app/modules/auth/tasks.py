import asyncio

from app.core import email


async def send_verification_email(ctx, to_email: str, token: str) -> None:
    """arq worker task: send the verification email (resend's SDK is sync, so run it off-loop)."""
    await asyncio.to_thread(email.send_verification_email, to_email, token)
