# Menu domain

## Models and rules

FoodTruck 1:N Menu 1:N MenuCategory 1:N MenuItem 1:N ModifierGroup 1:N ModifierOption.
Menu also records its creating user (1:N). Shared truck owners can manage the same menus. Customers and guests can browse published menus; only owner-role members and admins can manage them.

Menus are inactive by default. Public reads require an active truck and active menu; inactive categories, unavailable items, inactive modifier groups and unavailable options are omitted. A closed but active truck remains browsable. Checkout will enforce operating status and availability later.

Prices use nonnegative decimals in AUD (initial single-currency assumption). Modifier options have nonnegative extra prices. Selection limits must be valid; actual choices, required-group availability and final pricing are validated by the future cart domain. Items belong to one category; cross-menu reuse is deferred. Parent links are immutable in the API. No hard-delete endpoint; use availability/active flags. No image uploads or scheduling yet.

## API

Base: /api/v1/menu/

| Path | Methods | Access |
| --- | --- | --- |
| trucks/{truck_id}/ | GET | Public |
| {id}/ | GET | Public |
| manage/trucks/{id}/menus/ | GET, POST | Owner/admin |
| manage/menus/{id}/ | GET, PATCH | Owner/admin |
| manage/menus/{id}/categories/ | GET, POST | Owner/admin |
| manage/categories/{id}/ | GET, PATCH | Owner/admin |
| manage/categories/{id}/items/ | GET, POST | Owner/admin |
| manage/items/{id}/ | GET, PATCH | Owner/admin |
| manage/items/{id}/modifier-groups/ | GET, POST | Owner/admin |
| manage/modifier-groups/{id}/ | GET, PATCH | Owner/admin |
| manage/modifier-groups/{id}/options/ | GET, POST | Owner/admin |
| manage/options/{id}/ | GET, PATCH | Owner/admin |

Public responses include nested categories, items and modifiers. List endpoints are paginated. Protected requests use Bearer JWT. Parent resource is determined by URL, not request data. Cross-truck access returns 404; insufficient role returns 403.

Example bodies: menu {"name":"Lunch","is_active":true}; category {"name":"Momos"}; item {"name":"Chicken Momo","price":"12.00"}; modifier group {"name":"Sauce","min_selections":0,"max_selections":1}; option {"name":"Chilli","price_delta":"1.00"}.

## Verification

Tests cover full hierarchy creation, multiple menus, guest visibility, hidden items/options, cross-truck isolation, admin access, price validation and immutable parents. Runtime testing and migrations remain pending. Run makemigrations accounts foodtrucks menu, migrate, setup_roles, check and test in a configured environment.

Future work: subscription quotas, cart selection validation, menu item reuse if needed, media and scheduling.
