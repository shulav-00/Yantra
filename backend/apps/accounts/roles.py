from enum import Enum

class Role(str, Enum):
    ADMIN = "Admin"
    CUSTOMER = "Customer"
    FOOD_TRUCK_OWNER = "Food Truck Owner"
