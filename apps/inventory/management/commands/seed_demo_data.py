"""Management command to populate idempotent demo data for local evaluation."""

from typing import Any

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.announcements.models import Announcement
from apps.inventory.models import Product, StockMovement
from apps.orders.models import Order
from apps.orders.services import place_order, update_order_status

User = get_user_model()

DEMO_USERS = [
    {
        "username": "admin_demo",
        "email": "admin@inventory.local",
        "first_name": "Admin",
        "last_name": "Manager",
        "department": "Operations",
        "phone": "+91-9876543210",
        "address": "HQ Floor 3, Operations Wing",
        "is_superuser": True,
        "is_staff": True,
        "can_issue_orders": True,
    },
    {
        "username": "issuer_demo",
        "email": "issuer@inventory.local",
        "first_name": "Priya",
        "last_name": "Deshmukh",
        "department": "Warehouse",
        "phone": "+91-9876543211",
        "address": "Central Store Room B",
        "is_superuser": False,
        "is_staff": False,
        "can_issue_orders": True,
    },
    {
        "username": "staff_demo",
        "email": "staff@inventory.local",
        "first_name": "Rohan",
        "last_name": "Kulkarni",
        "department": "Engineering",
        "phone": "+91-9876543212",
        "address": "Building A, Desk 14",
        "is_superuser": False,
        "is_staff": False,
        "can_issue_orders": False,
    },
    {
        "username": "staff_alice",
        "email": "alice@inventory.local",
        "first_name": "Alice",
        "last_name": "Fernandes",
        "department": "Design",
        "phone": "+91-9876543213",
        "address": "Studio Wing, Desk 06",
        "is_superuser": False,
        "is_staff": False,
        "can_issue_orders": False,
    },
]

DEMO_PRODUCTS = [
    {
        "name": "Dell Latitude 5440 Laptop",
        "model_no": "DL-5440-I7",
        "category": Product.Category.HARDWARE,
        "quantity": 18,
        "low_stock_threshold": 5,
        "description": "14-inch business laptop, 16GB RAM, 512GB NVMe SSD.",
    },
    {
        "name": "Logitech MX Master 3S Mouse",
        "model_no": "LG-MX3S-BLK",
        "category": Product.Category.HARDWARE,
        "quantity": 25,
        "low_stock_threshold": 6,
        "description": "Wireless ergonomic productivity mouse.",
    },
    {
        "name": "Dell UltraSharp 27 Monitor",
        "model_no": "DL-U2723QE",
        "category": Product.Category.HARDWARE,
        "quantity": 4,
        "low_stock_threshold": 5,
        "description": "27-inch 4K USB-C hub monitor.",
    },
    {
        "name": "JetBrains All Products Pack",
        "model_no": "JB-APP-ANNUAL",
        "category": Product.Category.SOFTWARE,
        "quantity": 12,
        "low_stock_threshold": 3,
        "description": "1-year developer IDE seat license.",
    },
    {
        "name": "Microsoft 365 Business Seat",
        "model_no": "MS-365-BIZ",
        "category": Product.Category.SOFTWARE,
        "quantity": 30,
        "low_stock_threshold": 5,
        "description": "Annual productivity suite license.",
    },
    {
        "name": "HP 58A Black Toner Cartridge",
        "model_no": "HP-CF258A",
        "category": Product.Category.CONSUMABLE,
        "quantity": 3,
        "low_stock_threshold": 4,
        "description": "LaserJet Pro replacement black toner.",
    },
    {
        "name": "A4 Printer Paper Ream (500 Sheets)",
        "model_no": "PP-A4-80GSM",
        "category": Product.Category.CONSUMABLE,
        "quantity": 45,
        "low_stock_threshold": 10,
        "description": "80 GSM bright white copy paper.",
    },
    {
        "name": "USB-C to Ethernet Adapter",
        "model_no": "ANC-USBC-ETH",
        "category": Product.Category.OTHER,
        "quantity": 0,
        "low_stock_threshold": 5,
        "description": "Gigabit wired network dongle for ultrabooks.",
    },
]


class Command(BaseCommand):
    help = "Seed realistic demo users, products, orders, and an announcement idempotently."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument(
            "--password",
            default="DemoPass123!",
            help="Password assigned to newly created demo users (default: DemoPass123!).",
        )

    @transaction.atomic
    def handle(self, *args: Any, **options: Any) -> None:
        password: str = options["password"]

        users_by_name: dict[str, Any] = {}
        created_users = 0
        for spec in DEMO_USERS:
            user, created = User.objects.get_or_create(
                username=spec["username"],
                defaults={
                    "email": spec["email"],
                    "first_name": spec["first_name"],
                    "last_name": spec["last_name"],
                    "department": spec["department"],
                    "phone": spec["phone"],
                    "address": spec["address"],
                    "is_superuser": spec["is_superuser"],
                    "is_staff": spec["is_staff"],
                    "can_issue_orders": spec["can_issue_orders"],
                },
            )
            if created:
                user.set_password(password)
                user.save()
                created_users += 1
            users_by_name[user.username] = user

        admin_user = users_by_name["admin_demo"]
        issuer_user = users_by_name["issuer_demo"]
        staff_user = users_by_name["staff_demo"]
        alice_user = users_by_name["staff_alice"]

        products_by_model: dict[str, Product] = {}
        created_products = 0
        for spec in DEMO_PRODUCTS:
            product, created = Product.objects.get_or_create(
                model_no=spec["model_no"],
                defaults=spec,
            )
            if created:
                created_products += 1
                if product.quantity > 0:
                    StockMovement.objects.create(
                        product=product,
                        reason=StockMovement.Reason.INITIAL,
                        delta=product.quantity,
                        quantity_after=product.quantity,
                        actor=admin_user,
                        note="Seeded initial catalog stock",
                    )
            products_by_model[product.model_no] = product

        created_orders = 0
        if not Order.objects.exists():
            o1 = place_order(
                staff=staff_user,
                product_id=products_by_model["DL-5440-I7"].pk,
                quantity=2,
                notes="New onboarding engineers",
            )
            update_order_status(actor=issuer_user, order_id=o1.pk, new_status=Order.Status.ISSUED)

            o2 = place_order(
                staff=alice_user,
                product_id=products_by_model["LG-MX3S-BLK"].pk,
                quantity=3,
                notes="Design team peripherals",
            )
            update_order_status(actor=admin_user, order_id=o2.pk, new_status=Order.Status.ISSUED)

            place_order(
                staff=staff_user,
                product_id=products_by_model["JB-APP-ANNUAL"].pk,
                quantity=1,
                notes="PyCharm license for sprint",
            )
            place_order(
                staff=alice_user,
                product_id=products_by_model["PP-A4-80GSM"].pk,
                quantity=4,
                notes="Print proofs for review",
            )
            o5 = place_order(
                staff=staff_user,
                product_id=products_by_model["MS-365-BIZ"].pk,
                quantity=2,
                notes="Duplicate request",
            )
            update_order_status(actor=issuer_user, order_id=o5.pk, new_status=Order.Status.CANCELLED)
            created_orders = 5

        created_notices = 0
        if not Announcement.objects.exists():
            Announcement.objects.create(
                title="Quarterly Stock Audit",
                message=(
                    "Please submit hardware and peripheral requests before Friday 17:00 IST. "
                    "Contact the warehouse issuer desk for urgent replacements."
                ),
                priority=Announcement.Priority.INFO,
                is_active=True,
                updated_by=admin_user,
            )
            created_notices = 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete: {created_users} users, {created_products} products, "
                f"{created_orders} orders, {created_notices} announcements created."
            )
        )
