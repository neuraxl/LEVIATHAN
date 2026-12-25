from __future__ import annotations
import hashlib, hmac, secrets
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from app.core.persistence import SQLiteStore

class AuthenticationError(ValueError):
    pass

class IdentityService:
    ITERATIONS = 310_000
    ROLES = {'admin', 'operator', 'observer'}
    def __init__(self, store=None):
        self.store = store or SQLiteStore()
    @staticmethod
    def _now():
        return datetime.now(timezone.utc)
    @classmethod
    def _hash(cls, password, salt=None):
        salt = salt or secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt, cls.ITERATIONS)
        return 'pbkdf2_sha256$' + str(cls.ITERATIONS) + '$' + salt.hex() + '$' + digest.hex()
    @staticmethod
    def _verify(password, encoded):
        try:
            algorithm, rounds, salt, expected = encoded.split('$')
            actual = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), int(rounds)).hex()
            return algorithm == 'pbkdf2_sha256' and hmac.compare_digest(actual, expected)
        except (ValueError, TypeError):
            return False
    @staticmethod
    def _digest(token):
        return hashlib.sha256(token.encode()).hexdigest()
    def create_organization(self, name, org_id=None):
        name = name.strip()
        if not name: raise ValueError('Organization name is required.')
        record = {'id': org_id or str(uuid4()), 'name': name, 'created_at': self._now().isoformat()}
        if self.store.get('organizations', record['id']): raise ValueError('Organization already exists.')
        self.store.put('organizations', record['id'], record)
        return record
    def create_user(self, email, password, organization_id, role='observer'):
        email = email.strip().lower()
        if '@' not in email: raise ValueError('A valid email address is required.')
        if len(password) < 12: raise ValueError('Password must contain at least 12 characters.')
        if role not in self.ROLES: raise ValueError('Unsupported role.')
        if not self.store.get('organizations', organization_id): raise ValueError('Organization not found.')
        if any(u['email'] == email for u in self.store.list('users')): raise ValueError('User already exists.')
        user = {'id': str(uuid4()), 'email': email, 'password_hash': self._hash(password), 'active': True, 'created_at': self._now().isoformat()}
        self.store.put('users', user['id'], user)
        membership = {'id': organization_id + ':' + user['id'], 'organization_id': organization_id, 'user_id': user['id'], 'role': role}
        self.store.put('memberships', membership['id'], membership)
        return {'id': user['id'], 'email': email, 'active': True}
    def login(self, email, password):
        email = email.strip().lower()
        user = next((u for u in self.store.list('users') if u['email'] == email), None)
        if not user or not user['active'] or not self._verify(password, user['password_hash']): raise AuthenticationError('Invalid email or password.')
        token = secrets.token_urlsafe(32)
        digest = self._digest(token)
        expiry = self._now() + timedelta(hours=12)
        self.store.put('sessions', digest, {'id': digest, 'user_id': user['id'], 'expires_at': expiry.isoformat(), 'revoked': False})
        return {'access_token': token, 'token_type': 'bearer', 'expires_at': expiry.isoformat()}
    def authenticate(self, token):
        session = self.store.get('sessions', self._digest(token))
        if not session or session['revoked']: raise AuthenticationError('Invalid or revoked session.')
        if datetime.fromisoformat(session['expires_at']) <= self._now(): raise AuthenticationError('Session expired.')
        user = self.store.get('users', session['user_id'])
        if not user or not user['active']: raise AuthenticationError('User is inactive.')
        memberships = [m for m in self.store.list('memberships') if m['user_id'] == user['id']]
        return {'id': user['id'], 'email': user['email'], 'memberships': [{'organization_id': m['organization_id'], 'role': m['role']} for m in memberships]}
    def logout(self, token):
        digest = self._digest(token)
        session = self.store.get('sessions', digest)
        if session:
            session['revoked'] = True
            self.store.put('sessions', digest, session)
