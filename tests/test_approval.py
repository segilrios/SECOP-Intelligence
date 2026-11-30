from processing.approval import verify_password
from scripts.configurar_aprobador import password_hash


def test_local_password_hash_verification():
    encoded = password_hash("contraseña sintética suficientemente larga")
    assert verify_password("contraseña sintética suficientemente larga", encoded)
    assert not verify_password("otra contraseña", encoded)
    assert not verify_password("otra contraseña", "hash malformado")
