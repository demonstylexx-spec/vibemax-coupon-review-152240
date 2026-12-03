#!/usr/bin/env python3
"""Find one issuer-example test code and inspect its confirmed Shopify ID."""
import argparse
import getpass
import hashlib
import hmac
import json
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import warnings


class NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def signed_request(endpoint, shop, key, operation, operation_id, variables, timestamp):
    if operation not in {"FIND", "INSPECT"}:
        raise ValueError("This client supports FIND and INSPECT.")
    body = json.dumps({"operation": operation, "operationId": operation_id,
                       "variables": variables}, separators=(",", ":")).encode("utf-8")
    signature = hmac.new(key.encode("ascii"), timestamp.encode("ascii") + b"\n" + body,
                         hashlib.sha256).hexdigest()
    return urllib.request.Request(endpoint, data=body, method="POST", headers={
        "Accept": "application/json", "Content-Type": "application/json",
        "x-vibemax-shop": shop, "x-vibemax-timestamp": timestamp,
        "x-vibemax-signature": signature})


def read_operation(opener, endpoint, shop, key, operation, operation_id, variables):
    timestamp = str(time.time_ns() // 1_000_000)
    request = signed_request(endpoint, shop, key, operation, operation_id, variables, timestamp)
    try:
        with opener.open(request, timeout=20) as response:
            if response.status != 200 or response.headers.get_content_type() != "application/json":
                raise ValueError(f"{operation} did not return the expected JSON response.")
            result = json.loads(response.read())
    except urllib.error.HTTPError as error:
        raise ValueError(f"{operation} returned HTTP {error.code}. Verify the installation, endpoint and current connection.") from error
    if not isinstance(result, dict) or result.get("errors") or result.get("error") or not isinstance(result.get("data"), dict):
        raise ValueError(f"{operation} returned no confirmed result.")
    return result["data"]


def inspect(args):
    origin = urllib.parse.urlsplit(args.origin)
    if (origin.scheme != "https" or not origin.hostname or origin.path not in {"", "/"}
            or origin.username is not None or origin.password is not None or origin.query or origin.fragment):
        raise ValueError("Enter the trusted HTTPS app origin for the installed test app.")
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.myshopify\.com", args.shop):
        raise ValueError("Enter the canonical domain of the installed development store.")
    if not re.fullmatch(r"[1-9][0-9]{0,19}", args.admin_discount_id):
        raise ValueError("Enter the numeric ID from the new coupon's Shopify Admin details URL.")
    with args.command.open("rb") as src:
        raw = src.read(65537)
    if len(raw) > 65536:
        raise ValueError("The test command is too large.")
    command = json.loads(raw)
    code = command["variables"]["input"]["code"]
    if (command["operation"] != "CREATE" or not re.fullmatch(r"development:issuer-example:[0-9a-f-]{36}", command["operationId"])
            or not re.fullmatch(r"ISSUER-TEST-[A-F0-9]{14}", code)):
        raise ValueError("Use the saved development fixture from issuer_approval.py sample.")
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        key = getpass.getpass("Connection key for this installation (hidden): ")
    if not re.fullmatch(r"[a-f0-9]{64}", key):
        raise ValueError("Check the format of the installation's connection key.")
    endpoint = args.origin.rstrip("/") + "/internal/coupons"
    opener = urllib.request.build_opener(NoRedirects)
    op_id = command["operationId"]
    found = read_operation(opener, endpoint, args.shop, key, "FIND", op_id + ":find", {"code": code})
    if found.get("codeDiscountNodeByCode") is None:
        raise ValueError("FIND returned no confirmed matching node. Check the original creation result.")
    if not isinstance(found["codeDiscountNodeByCode"], dict):
        raise ValueError("FIND returned an unexpected node.")
    gid = found["codeDiscountNodeByCode"].get("id")
    if gid != "gid://shopify/DiscountCodeNode/" + args.admin_discount_id:
        raise ValueError("FIND returned a different ID from the coupon shown in Shopify Admin.")
    response = read_operation(opener, endpoint, args.shop, key, "INSPECT", op_id + ":inspect", {"id": gid})
    node = response.get("discountNode")
    discount = node.get("discount") if isinstance(node, dict) else None
    if not isinstance(discount, dict) or not isinstance(discount.get("status"), str) or type(discount.get("asyncUsageCount")) is not int:
        raise ValueError("INSPECT returned no confirmed status or usage count.")
    return {"code": code, "discountId": gid, "status": discount["status"], "asyncUsageCount": discount["asyncUsageCount"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin", required=True, help="Verified HTTPS origin of the same installed test app.")
    parser.add_argument("--shop", required=True)
    parser.add_argument("--command", required=True, type=Path)
    parser.add_argument("--admin-discount-id", required=True)
    try:
        print(json.dumps(inspect(parser.parse_args()), indent=2))
    except (OSError, ValueError, KeyError, TypeError, EOFError, getpass.GetPassWarning) as error:
        sys.exit("Coupon inspection: " + str(error))
