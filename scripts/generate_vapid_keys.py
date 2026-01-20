#!/usr/bin/env python3
"""Generate VAPID keys for Web Push notifications.

Run once, then add to your .env file:
    VAPID_PUBLIC_KEY=...
    VAPID_PRIVATE_KEY=...
    VAPID_CLAIMS_EMAIL=mailto:your@email.com
"""

import base64


def generate_vapid_keys() -> tuple[str, str]:
    """Generate a VAPID keypair using cryptography library."""
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric import ec
    except ImportError:
        print("Install cryptography: uv add cryptography")
        raise SystemExit(1)

    # Generate private key
    private_key = ec.generate_private_key(ec.SECP256R1())

    # Get raw private key bytes (32 bytes for P-256)
    private_bytes = private_key.private_numbers().private_value.to_bytes(32, "big")
    private_b64 = base64.urlsafe_b64encode(private_bytes).decode().rstrip("=")

    # Get raw public key bytes (uncompressed point, 65 bytes, skip first byte)
    public_key = private_key.public_key()
    public_bytes = public_key.public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )
    public_b64 = base64.urlsafe_b64encode(public_bytes).decode().rstrip("=")

    return public_b64, private_b64


def main() -> None:
    """Generate and print VAPID keys."""
    public_key, private_key = generate_vapid_keys()

    print("Add these to your .env file:\n")
    print(f"VAPID_PUBLIC_KEY={public_key}")
    print(f"VAPID_PRIVATE_KEY={private_key}")
    print("VAPID_CLAIMS_EMAIL=mailto:your@email.com")
    print("\nPublic key for frontend applicationServerKey:")
    print(public_key)


if __name__ == "__main__":
    main()
