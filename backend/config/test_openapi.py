from django.test import SimpleTestCase
from drf_spectacular.generators import SchemaGenerator


class OpenAPIContractTests(SimpleTestCase):
    def test_core_contract(self):
        schema = SchemaGenerator().get_schema(request=None, public=True)
        paths = schema["paths"]
        for prefix in ("accounts", "foodtrucks", "menu", "cart", "subscriptions", "orders", "payments"):
            self.assertTrue(any(p.startswith(f"/api/v1/{prefix}/") for p in paths), prefix)
        checkout = paths["/api/v1/orders/checkout/"]["post"]
        self.assertIn({"GuestCartToken": []}, checkout["security"])
        self.assertIn("201", checkout["responses"])
        self.assertIn("requestBody", checkout)
        self.assertIn({"jwtAuth": []}, checkout["security"])
        for path, methods in paths.items():
            if path.startswith("/api/v1/payments/webhooks/"):
                self.assertEqual(methods["post"]["security"], [{"StripeSignature": []}])
        self.assertIn("GuestOrderToken", schema["components"]["securitySchemes"])

    def test_distinct_order_and_menu_components(self):
        schema = SchemaGenerator().get_schema(request=None, public=True)
        components = schema["components"]["schemas"]
        self.assertIn("unit_price", components["OrderItem"]["properties"])
        self.assertIn("line_total", components["OrderItem"]["properties"])
        self.assertIn("price", components["Item"]["properties"])
        self.assertNotIn("line_total", components["Item"]["properties"])
        self.assertEqual(components["Order"]["properties"]["items"]["items"]["$ref"],
                         "#/components/schemas/OrderItem")
        ids = [operation["operationId"] for path in schema["paths"].values()
               for method, operation in path.items() if method in ("get", "post", "patch", "put", "delete")]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn("cart_clear_items", ids)
        self.assertIn("cart_remove_item", ids)
