#!/usr/bin/env python3
"""Generate a synthetic CREATE command or sign an existing issuer-approved command offline."""

import argparse
import base64
from datetime import datetime, timedelta, timezone
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import sys
import time
import uuid
import warnings


def sample_command(customer_id, currency, rule):
    if not re.fullmatch(r"[1-9][0-9]{0,19}", customer_id):
        raise ValueError("Enter the numeric ID at the end of the test customer's Admin URL.")
    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise ValueError("Enter a three-letter uppercase checkout currency, such as IDR or USD.")

    issued = datetime.now(timezone.utc).replace(microsecond=0)
    identity = uuid.uuid4()
    shipping = rule == "shipping"
    title = "Issuer sample domestic shipping" if shipping else "Issuer sample welcome coupon"
    config = {
        "version": 1,
        "countryCode": "ID",
        "currencyCode": currency,
        "discountType": "FREE_SHIPPING" if shipping else "FIXED_AMOUNT",
        "value": 0 if shipping else (15000 if currency == "IDR" else 15),
        "minimumSpend": 0 if shipping else (150000 if currency == "IDR" else 150),
        "productIds": [],
        "message": title,
    }
    if shipping:
        config["deliveryScope"] = {"mode": "DOMESTIC_ONLY", "countryCode": "ID"}

    discount = {
        "title": title,
        "code": "ISSUER-TEST-" + identity.hex[:14].upper(),
        "startsAt": issued.isoformat(),
        "endsAt": (issued + timedelta(days=30)).isoformat(),
        "functionHandle": "vibemax-member-coupon",
        "discountClasses": ["SHIPPING" if shipping else "ORDER"],
        "context": {"customers": {"add": ["gid://shopify/Customer/" + customer_id]}},
        "combinesWith": {"orderDiscounts": False, "productDiscounts": False, "shippingDiscounts": False},
        "appliesOnOneTimePurchase": True,
        "appliesOnSubscription": False,
        "usageLimit": 1,
        "appliesOncePerCustomer": True,
        "metafields": [{
            "namespace": "$app", "key": "function-configuration", "type": "json",
            "value": json.dumps(config, separators=(",", ":")),
        }],
    }
    return {
        "operation": "CREATE",
        "operationId": "development:issuer-example:" + str(identity),
        "variables": {"input": discount},
    }


def sign_approval(raw, shop, key, now_ms):
    shop = shop.lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.myshopify\.com", shop):
        raise ValueError("Enter your installed myshopify.com domain without a scheme, path or spaces.")
    if len(raw) > 65536:
        raise ValueError("The CREATE command exceeds the 65,536-byte limit.")
    command = json.loads(raw.decode("utf-8"))
    if not isinstance(command, dict) or command.get("operation") != "CREATE" or not command.get("operationId"):
        raise ValueError("Use an issuer-approved CREATE envelope with its original operationId.")
    if not re.fullmatch(r"[0-9a-f]{64}", key):
        raise ValueError("Enter the 64-character connection key provided by the installed app.")

    # Ten minutes leaves room inside the app's 15-minute acceptance window.
    expires = str(now_ms + 600_000)
    payload = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    signed = "\n".join(["coupon-approval-v1", shop, expires, payload]).encode("utf-8")
    mac = hmac.new(key.encode("ascii"), signed, hashlib.sha256).hexdigest()
    return ".".join([expires, payload, mac])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="action", required=True)
    sample = subcommands.add_parser("sample", help="Prepare one unsigned development-store test command.")
    sample.add_argument("--customer-id", required=True)
    sample.add_argument("--currency", required=True)
    sample.add_argument("--rule", choices=["welcome", "shipping"], required=True)
    sample.add_argument("--out", required=True, type=Path, help="A new private file for the unsigned command.")
    sign = subcommands.add_parser("sign", help="Print a short-lived approval for an existing CREATE command.")
    sign.add_argument("--shop", required=True)
    sign.add_argument("--command", required=True, type=Path)
    args = parser.parse_args()

    if args.action == "sample":
        command = sample_command(args.customer_id, args.currency, args.rule)
        with open(args.out, "x", encoding="utf-8", opener=private_opener) as output:
            json.dump(command, output, indent=2)
            output.write("\n")
        print("Saved the unsigned command. Coupon code: " + command["variables"]["input"]["code"])
        return

    with args.command.open("rb") as command_file:
        raw = command_file.read(65537)
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        key = getpass.getpass("Store connection key (hidden): ")
    print(sign_approval(raw, args.shop, key, time.time_ns() // 1_000_000))


def private_opener(path, flags):
    return os.open(path, flags, 0o600)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, EOFError, getpass.GetPassWarning) as error:
        sys.exit("Approval example: " + str(error))
