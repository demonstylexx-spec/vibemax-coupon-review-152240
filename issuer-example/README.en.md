# Test the merchant’s Approved coupon form

The main review walkthrough uses **Review sample coupon** inside a development store. This optional exercise tests the other input to the same creation flow. A membership issuer approves terms for a particular store and customer, signs the approval on its server, and hands it to an authorized merchant. The merchant can then read the terms and choose **Create discount** in Shopify Admin.

The included Python 3 script runs offline with the standard library. It prepares an unsigned test command, then signs that exact command with the installed store’s connection key. Shopify receives the creation request when the merchant confirms it in the app.

## Steps on a development store

1. Use a development store you control, with a published product and a synthetic customer. In Shopify Admin, open **Customers** and select that customer. For a page ending in `/customers/123456789`, the ID to enter is `123456789`. Substitute the number from your own store.
2. In **Apps → VibeMax Coupon Executor → Connect your issuing backend**, review the terms. On a fresh installation, select the authorization checkbox and **Generate connection key**, then transfer the key privately to your issuer. If your test store already has a connected issuer, use its existing authorized key. Generating another key rotates the connection immediately and invalidates approvals signed with the previous key. The script prompts for the key in a local terminal with echo disabled. Keep the key out of command arguments, files, recordings, support requests and the coupon-approval field.
3. In the directory containing `issuer_approval.py`, prepare one unsigned test command. Replace the sample ID and currency below. Keep the resulting file private and available for the duration of the exercise.

       python3 issuer_approval.py sample --customer-id 123456789 --currency IDR --rule welcome --out welcome-command.json

   The example prints the generated coupon code. The file records that code, the original operation ID, the assigned customer, the amount, the minimum subtotal and the 30-day validity. The test command is restricted to Shopify development stores. The IDR example gives Rp 15,000 off Rp 150,000. Other currencies use 15 off 150 in the chosen currency.
4. Sign the saved command. Replace the example domain with your installed store’s permanent `myshopify.com` domain. Enter its connection key at the hidden prompt.

       python3 issuer_approval.py sign --shop my-review-shop.myshopify.com --command welcome-command.json

   Copy the single output line. It is a short-lived, store-bound authorization containing the coupon terms, suitable for private delivery to the authorized merchant.
5. In **Discounts → Create discount → VibeMax Member Coupon**, paste the output into **Approved coupon → Coupon approval**. Choose **Review approval**. Check the code, customer, value, threshold and dates against the saved command. Choose **Create discount**, select **View discount details**, and reopen the same coupon from **Discounts**. Follow the checkout steps in the main reviewer instructions.
6. To test a separate domestic shipping coupon, run step 3 with `--rule shipping --out shipping-command.json`, then sign that new file. Use an Indonesian destination and an eligible paid shipping method. Remove the welcome code before applying the shipping code.

When an approval expires before confirmation, sign the same saved command again. If creation has an uncertain outcome, check the exact coupon code in Shopify and reconcile the issuer’s operation before taking another action. A new sample is a different coupon.

## Reproduce the product-specific example shown in the film

Start a new welcome command using step 3 and your own synthetic customer's ID. Before signing, open that unsigned file in a JSON editor. Under `variables.input`, keep the generated code, operation ID and assigned customer. Set `endsAt` to seven days after `startsAt` in UTC. In the first metafield’s `value` (a JSON-encoded string), keep the existing currency at `IDR`, set `value` to `12000` and `minimumSpend` to `150000`, and set `productIds` to an array containing the Shopify product GID. Get the number from the selected product page in your own Shopify Admin. For a URL ending in `/products/123456789`, use `["gid://shopify/Product/123456789"]`. Preserve the metafield’s JSON string encoding and save once, before signing. Use this saved version for both creation and receipt recovery.

Follow steps 4 and 5. Confirm that the preview names the intended product ID and shows seven days, Rp 12,000 off, the Rp 150,000 minimum, the correct customer and one use. Add two units of your eligible Rp 100,000 product to checkout and apply the new code as the assigned customer. With Rp 200,000 in qualifying merchandise the expected deduction is Rp 12,000. Your store determines shipping and taxes. See [the receipt recovery exercise](recovery.en.md) to compare the created discount ID and current status.

## Implementing the handoff in an issuing system

Use the exact UTF-8 bytes of the issuer’s persisted, approved Shopify CREATE envelope. Preserve the operation ID and bytes, including whitespace, across the Admin handoff and any server-side recovery. The script’s sample shows the supported Function handle `vibemax-member-coupon`, a single Shopify Customer GID, the discount class, the one-use settings and the app-owned configuration metafield. In a deployed issuer, use the terms and stable identifiers from its approved business transaction.

| Interface | What the issuer signs | What the authorized recipient receives |
| --- | --- | --- |
| **Approved coupon** in the embedded Admin form | Encode the exact CREATE body as unpadded base64url. Join `coupon-approval-v1`, the lowercase shop domain, the decimal expiry in Unix milliseconds, and that encoded payload with a single LF between fields. Compute lowercase hex HMAC-SHA256 using the UTF-8 text of the connection key. | Give the merchant `expiryMs.payload.mac`. The server accepts at most 15 minutes of remaining validity. The offline example uses 10 minutes. |
| Direct server **POST /internal/coupons** | Join the decimal request timestamp in Unix milliseconds, one LF, and the original raw JSON body. Compute lowercase hex HMAC-SHA256 with the connection key as UTF-8 text. The server accepts timestamps within two minutes of its clock. | Send the JSON body with `Content-Type: application/json` and the `x-vibemax-shop`, `x-vibemax-timestamp` and `x-vibemax-signature` headers. |

Each interface authenticates its own representation. This exercise uses the Admin form throughout. For external issuer acceptance, verify the actual issuer’s signing, private handoff, exact-code recovery and saved Shopify discount reference in its own test environment.
