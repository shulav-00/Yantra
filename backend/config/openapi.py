def apply_security_contract(result, generator, request, public):
    schemes = result.setdefault("components", {}).setdefault("securitySchemes", {})
    for name, header in (("GuestCartToken", "X-Guest-Token"), ("GuestOrderToken", "X-Order-Token"), ("StripeSignature", "Stripe-Signature")):
        schemes[name] = {"type": "apiKey", "in": "header", "name": header}
    for path, item in result["paths"].items():
        for method, operation in item.items():
            if method not in ("get", "post", "patch", "put", "delete"):
                continue
            if path.startswith("/api/v1/cart/") and not any(path.endswith(s) for s in ("guest/", "merge/", "admin/")):
                operation["security"] = [{"jwtAuth": []}, {"GuestCartToken": []}]
            elif path == "/api/v1/realtime/ticket/":
                operation["security"] = [{"jwtAuth": []}, {"GuestOrderToken": []}]
            elif path == "/api/v1/orders/checkout/":
                operation["security"] = [{"jwtAuth": []}, {"GuestCartToken": []}]
            elif path.startswith("/api/v1/orders/{") or path.startswith("/api/v1/payments/orders/"):
                operation["security"] = [{"jwtAuth": []}, {"GuestOrderToken": []}]
            elif path.startswith("/api/v1/payments/webhooks/"):
                operation["security"] = [{"StripeSignature": []}]
    return result
