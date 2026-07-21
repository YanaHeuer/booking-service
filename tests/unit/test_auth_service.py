import pytest

from app.services.auth_service import AuthService, EmailAlreadyRegisteredError, InvalidCredentialsError


@pytest.mark.asyncio
async def test_register_creates_user(db_session):
    service = AuthService(db_session)
    user = await service.register(email="new@example.com", password="strongpass123")

    assert user.email == "new@example.com"
    assert user.hashed_password != "strongpass123"  # must be hashed, not plaintext


@pytest.mark.asyncio
async def test_register_duplicate_email_raises(db_session, test_user):
    service = AuthService(db_session)
    with pytest.raises(EmailAlreadyRegisteredError):
        await service.register(email=test_user.email, password="anotherpass123")


@pytest.mark.asyncio
async def test_authenticate_with_correct_password_returns_token(db_session, test_user):
    service = AuthService(db_session)
    token = await service.authenticate(email=test_user.email, password="testpass123")

    assert isinstance(token, str) and len(token) > 0


@pytest.mark.asyncio
async def test_authenticate_with_wrong_password_raises(db_session, test_user):
    service = AuthService(db_session)
    with pytest.raises(InvalidCredentialsError):
        await service.authenticate(email=test_user.email, password="wrongpassword")
