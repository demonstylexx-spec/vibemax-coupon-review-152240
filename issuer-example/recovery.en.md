# Find and inspect the coupon created in Shopify Admin

Use this check after completing the **Approved coupon** exercise in [the issuer walkthrough](README.en.md). The issuer looks up the exact saved code, compares the returned Shopify ID with the one the merchant saw, and then reads the discount’s current status and usage count. These two server requests also illustrate how the issuer investigates a missing creation receipt.

1. Keep the original unsigned command file from the issuer exercise. In Shopify Admin, reopen the newly created coupon from **Discounts** and note the number at the end of its details URL. Confirm the displayed code matches the code in the saved command.
2. On the issuing server or the reviewer’s local terminal, use Python 3 to run the companion client. Set `APP_ORIGIN` to the verified HTTPS origin of the same installed test app, `SHOP_DOMAIN` to the development store’s canonical domain and `DISCOUNT_ID` to the number just observed. In the directory containing the two Python files, run:

       python3 inspect_coupon.py --origin "$APP_ORIGIN" --shop "$SHOP_DOMAIN" --command welcome-command.json --admin-discount-id "$DISCOUNT_ID"

   Enter the existing connection key for this installation at the hidden prompt. A freshly generated key rotates the installation’s connection, so use the same key used to sign the approval. Keep the key in the issuing environment throughout the exercise.
3. On success, the output shows the **exact code**, **Shopify DiscountCodeNode ID**, **status**, and **asyncUsageCount**. A current, newly created coupon should normally show `ACTIVE`. Usage counts are asynchronous; stopping at the calculated checkout total does not complete an order. If either read is inconclusive or the ID differs, retain the original receipt and check the discount in Admin before taking any further action.

The client sends exactly one **FIND** and, after the local ID check, one **INSPECT** to `POST /internal/coupons`. Both are read operations. Each request uses the installed shop’s canonical domain and a current 13-digit Unix-millisecond timestamp. The issuer signs the timestamp, one LF and the exact UTF-8 JSON bytes with HMAC-SHA256 and sends the lowercase hexadecimal signature in `x-vibemax-signature`. The other required headers are `x-vibemax-timestamp`, `x-vibemax-shop` and `Content-Type: application/json`. The merchant’s **Approved coupon** field uses the separate short-lived signature described in the issuer walkthrough.

| Operation | Input and response |
| --- | --- |
| FIND | Set `variables.code` to the exact original code. Read `data.codeDiscountNodeByCode.id`. |
| INSPECT | Pass that entire ID unchanged in `variables.id`. Read `data.discountNode.discount.status` and `data.discountNode.discount.asyncUsageCount`. |
