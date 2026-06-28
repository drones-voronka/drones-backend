from cryptography.hazmat.primitives.serialization import load_pem_private_key, load_pem_public_key

from licensing.keygen import generate


# Генерация ключевой пары
def test_generate_returns_loadable_pair() -> None:
    priv_pem, pub_pem = generate()
    assert "PRIVATE KEY" in priv_pem
    assert "PUBLIC KEY" in pub_pem
    assert load_pem_private_key(priv_pem.encode(), password=None) is not None
    assert load_pem_public_key(pub_pem.encode()) is not None
