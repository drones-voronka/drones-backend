import argparse
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey


# Генерация пары
def generate() -> tuple[str, str]:
    priv = Ed25519PrivateKey.generate()
    priv_pem = priv.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    pub_pem = priv.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode()
    return priv_pem, pub_pem


# Точка входа
def main() -> None:
    parser = argparse.ArgumentParser(description="Генерация пары ключей Ed25519")
    parser.add_argument("--out-dir", default="keys")
    args = parser.parse_args()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    priv, pub = generate()
    (out / "private.pem").write_text(priv)
    (out / "public.pem").write_text(pub)
    print(f"ключи записаны в {out}/")


if __name__ == "__main__":
    main()
