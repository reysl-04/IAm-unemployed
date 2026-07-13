import resend

from app.core.config import settings

resend.api_key = settings.resend_api_key


def send_verification_email(to_email: str, token: str) -> None:
    """Send the account-verification email via Resend (called from the arq worker)."""
    verify_url = f"{settings.app_base_url}/auth/verify?token={token}"
    resend.Emails.send(
        {
            "from": settings.email_from,
            "to": [to_email],
            "subject": "Verify your email",
            "html": (
                "<p>Welcome to jobful-automata!</p>"
                f'<p><a href="{verify_url}">Click here to verify your email</a>.</p>'
            ),
        }
    )
