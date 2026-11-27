from app.core.config import settings
from app.core.exceptions import BadRequestError
from app.services.payments.base import PaymentProvider
from app.services.payments.mock_provider import MockPaymentProvider

# Extensible registry: add StripeProvider, PaymeProvider, ClickProvider, UzumBankProvider, PayPalProvider here.
PROVIDERS: dict[str, type[PaymentProvider]] = {
    "mock": MockPaymentProvider,
}


def get_payment_provider(provider_name: str | None = None) -> PaymentProvider:
    name = (provider_name or settings.PAYMENT_PROVIDER or "mock").lower()
    provider_cls = PROVIDERS.get(name)
    if not provider_cls:
        raise BadRequestError(
            f"Unsupported payment provider '{name}'. Available: {', '.join(PROVIDERS.keys())}"
        )
    return provider_cls()
