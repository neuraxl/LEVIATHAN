import pytest
from app.core.identity import AuthenticationError, IdentityService
from app.core.persistence import SQLiteStore

def build(tmp_path):
    service = IdentityService(SQLiteStore(tmp_path / 'identity.db'))
    service.create_organization('Studio', 'studio')
    user = service.create_user('AMI@example.com', 'un-mot-de-passe-solide-2026', 'studio', 'admin')
    return service, user

def test_password_is_hashed_and_login_works(tmp_path):
    service, user = build(tmp_path)
    stored = service.store.get('users', user['id'])
    assert 'un-mot-de-passe-solide-2026' not in str(stored)
    assert stored['password_hash'].startswith('pbkdf2_sha256$')
    token = service.login('ami@example.com', 'un-mot-de-passe-solide-2026')['access_token']
    assert service.authenticate(token)['memberships'][0]['role'] == 'admin'

def test_bad_password_rejected(tmp_path):
    service, _ = build(tmp_path)
    with pytest.raises(AuthenticationError):
        service.login('ami@example.com', 'mauvais-mot-de-passe')

def test_logout_revokes_token(tmp_path):
    service, _ = build(tmp_path)
    token = service.login('ami@example.com', 'un-mot-de-passe-solide-2026')['access_token']
    service.logout(token)
    with pytest.raises(AuthenticationError, match='revoked'):
        service.authenticate(token)

def test_roles_are_restricted_and_membership_scoped(tmp_path):
    service = IdentityService(SQLiteStore(tmp_path / 'identity.db'))
    service.create_organization('A', 'a')
    service.create_organization('B', 'b')
    user = service.create_user('user@example.com', 'a-long-secure-password', 'a', 'operator')
    token = service.login('user@example.com', 'a-long-secure-password')['access_token']
    assert service.authenticate(token)['memberships'] == [{'organization_id': 'a', 'role': 'operator'}]
    with pytest.raises(ValueError, match='Unsupported role'):
        service.create_user('other@example.com', 'a-long-secure-password', 'b', 'owner')
