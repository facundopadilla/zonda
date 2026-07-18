#!/usr/bin/env python
"""Generate a VAPID keypair for Web Push and print .env-ready lines.

Usage:
    python scripts/gen_vapid.py
"""

from __future__ import annotations

import base64

from py_vapid import Vapid


def main() -> None:
    vapid = Vapid()
    vapid.generate_keys()

    private_raw = vapid.private_key.private_numbers().private_value.to_bytes(32, "big")
    private_b64 = base64.urlsafe_b64encode(private_raw).rstrip(b"=").decode("utf-8")

    public_numbers = vapid.public_key.public_numbers()
    x = public_numbers.x.to_bytes(32, "big")
    y = public_numbers.y.to_bytes(32, "big")
    public_raw = b"\x04" + x + y
    public_b64 = base64.urlsafe_b64encode(public_raw).rstrip(b"=").decode("utf-8")

    print("# Add these to your .env file:")
    print(f"ZONDA_VAPID_PUBLIC_KEY={public_b64}")
    print(f"ZONDA_VAPID_PRIVATE_KEY={private_b64}")


if __name__ == "__main__":
    main()
