"""Use only the Ember application entry in the login Keychain."""


def yandex_token(token):
    from yandex_api import YandexError
    try:
        from keyring.backends.macOS import Keyring
        from keyring.errors import KeyringError
    except ImportError:
        raise YandexError('Install the macOS Keychain backend.') from None
    try:
        keychain = Keyring()
        if token is None:
            return keychain.get_password('Ember Music', 'yandex-music') or ''
        keychain.set_password('Ember Music', 'yandex-music', token)
        return token
    except (KeyringError, OSError):
        raise YandexError('Ember could not access macOS Keychain.') from None
