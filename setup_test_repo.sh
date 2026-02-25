#!/bin/bash
# Creates a sample Python project with intentional bugs for testing the agent.
# Run: bash setup_test_repo.sh

set -e

REPO_DIR="test_buggy_repo"

rm -rf "$REPO_DIR"
mkdir -p "$REPO_DIR/src" "$REPO_DIR/tests"

cd "$REPO_DIR"
git init
git config user.email "test@test.com"
git config user.name "Test"

# ─── src/__init__.py ───────────────────────────────
cat > src/__init__.py << 'EOF'
EOF

# ─── src/models.py ─────────────────────────────────
cat > src/models.py << 'EOF'
"""User and Order models."""

class User:
    def __init__(self, name: str, email: str, role: str = "user"):
        self.name = name
        self.email = email.strip().lower()
        self.role = role
        self.orders = []

    def add_order(self, order):
        self.orders.append(order)

    def total_spent(self) -> float:
        return sum(o.total() for o in self.orders)

    def __repr__(self):
        return f"User(name={self.name!r}, email={self.email!r})"


class Order:
    def __init__(self, items: list[dict], discount_pct: float = 0.0):
        """
        items: list of {"name": str, "price": float, "quantity": int}
        discount_pct: discount percentage (0-100)
        """
        self.items = items
        self.discount_pct = discount_pct

    def subtotal(self) -> float:
        return sum(item["price"] * item["quantity"] for item in self.items)

    def total(self) -> float:
        # BUG: discount is applied as a multiplier instead of a percentage
        # e.g., 10% discount multiplies by 10 instead of 0.9
        return self.subtotal() * (1 - self.discount_pct)

    def __repr__(self):
        return f"Order(items={len(self.items)}, total={self.total():.2f})"
EOF

# ─── src/user_service.py ──────────────────────────
cat > src/user_service.py << 'EOF'
"""User management service."""

from src.models import User


class UserService:
    def __init__(self):
        self._users: dict[str, User] = {}

    def register(self, name: str, email: str, role: str = "user") -> User:
        """Register a new user. Raises ValueError if email already exists."""
        normalized = email.strip().lower()
        if normalized in self._users:
            raise ValueError(f"Email already exists: {normalized}")
        user = User(name, email, role)
        self._users[normalized] = user
        return user

    def get_by_email(self, email: str) -> User:
        """Get user by email. Raises KeyError if not found."""
        # BUG: not normalizing the lookup email, so case mismatch causes KeyError
        return self._users[email]

    def get_all_admins(self) -> list[User]:
        """Return all users with admin role."""
        return [u for u in self._users.values() if u.role == "admin"]

    def deactivate(self, email: str) -> bool:
        """Remove a user. Returns True if removed, False if not found."""
        normalized = email.strip().lower()
        if normalized in self._users:
            del self._users[normalized]
            return True
        return False
EOF

# ─── src/analytics.py ──────────────────────────────
cat > src/analytics.py << 'EOF'
"""Analytics and reporting functions."""

from src.models import User


def top_spenders(users: list[User], n: int = 5) -> list[User]:
    """Return the top N users by total spending."""
    # BUG: sorting in ascending order instead of descending
    sorted_users = sorted(users, key=lambda u: u.total_spent())
    return sorted_users[:n]


def average_order_value(users: list[User]) -> float:
    """Calculate average order value across all users."""
    all_orders = []
    for user in users:
        all_orders.extend(user.orders)
    if not all_orders:
        return 0.0
    return sum(o.total() for o in all_orders) / len(all_orders)


def revenue_by_user(users: list[User]) -> dict[str, float]:
    """Return a dict of {email: total_spent} for each user."""
    return {user.email: user.total_spent() for user in users}
EOF

# ─── tests/__init__.py ─────────────────────────────
cat > tests/__init__.py << 'EOF'
EOF

# ─── tests/test_models.py ──────────────────────────
cat > tests/test_models.py << 'EOF'
"""Tests for models."""
import sys
sys.path.insert(0, ".")

from src.models import User, Order


def test_order_subtotal():
    order = Order(items=[
        {"name": "Widget", "price": 10.0, "quantity": 2},
        {"name": "Gadget", "price": 25.0, "quantity": 1},
    ])
    assert order.subtotal() == 45.0


def test_order_discount():
    """10% discount on a $100 order should give $90."""
    order = Order(
        items=[{"name": "Item", "price": 100.0, "quantity": 1}],
        discount_pct=10,
    )
    # This test FAILS because of the discount bug
    assert order.total() == 90.0, f"Expected 90.0, got {order.total()}"


def test_user_total_spent():
    user = User("Alice", "alice@example.com")
    user.add_order(Order(items=[{"name": "A", "price": 50.0, "quantity": 1}]))
    user.add_order(Order(items=[{"name": "B", "price": 30.0, "quantity": 2}]))
    assert user.total_spent() == 110.0
EOF

# ─── tests/test_user_service.py ────────────────────
cat > tests/test_user_service.py << 'EOF'
"""Tests for UserService."""
import sys
sys.path.insert(0, ".")

import pytest
from src.user_service import UserService


def test_register_and_get():
    svc = UserService()
    user = svc.register("Alice", "Alice@Example.COM")
    # This FAILS because get_by_email doesn't normalize
    found = svc.get_by_email("alice@example.com")
    assert found.name == "Alice"


def test_duplicate_registration():
    svc = UserService()
    svc.register("Alice", "alice@example.com")
    with pytest.raises(ValueError):
        svc.register("Alice2", "ALICE@EXAMPLE.COM")


def test_deactivate():
    svc = UserService()
    svc.register("Bob", "bob@test.com")
    assert svc.deactivate("BOB@TEST.COM") is True
    assert svc.deactivate("bob@test.com") is False
EOF

# ─── tests/test_analytics.py ──────────────────────
cat > tests/test_analytics.py << 'EOF'
"""Tests for analytics."""
import sys
sys.path.insert(0, ".")

from src.models import User, Order
from src.analytics import top_spenders, average_order_value


def test_top_spenders():
    users = []
    for i, (name, amount) in enumerate([
        ("Low", 10), ("Mid", 50), ("High", 100), ("Top", 200)
    ]):
        u = User(name, f"{name.lower()}@test.com")
        u.add_order(Order(items=[{"name": "x", "price": float(amount), "quantity": 1}]))
        users.append(u)

    # Should return Top and High (the top 2 spenders)
    result = top_spenders(users, n=2)
    names = [u.name for u in result]
    # This FAILS because top_spenders sorts ascending instead of descending
    assert names == ["Top", "High"], f"Expected ['Top', 'High'], got {names}"


def test_average_order_value_empty():
    assert average_order_value([]) == 0.0
EOF

# Initial commit
git add -A
git commit -m "Initial commit: user service with models and analytics"

# Second commit — simulating a bad deployment
cat > src/models.py << 'EOF'
"""User and Order models."""

class User:
    def __init__(self, name: str, email: str, role: str = "user"):
        self.name = name
        self.email = email.strip().lower()
        self.role = role
        self.orders = []

    def add_order(self, order):
        self.orders.append(order)

    def total_spent(self) -> float:
        return sum(o.total() for o in self.orders)

    def __repr__(self):
        return f"User(name={self.name!r}, email={self.email!r})"


class Order:
    def __init__(self, items: list[dict], discount_pct: float = 0.0):
        """
        items: list of {"name": str, "price": float, "quantity": int}
        discount_pct: discount percentage (0-100)
        """
        self.items = items
        self.discount_pct = discount_pct

    def subtotal(self) -> float:
        return sum(item["price"] * item["quantity"] for item in self.items)

    def total(self) -> float:
        # Refactored discount calculation
        return self.subtotal() * (1 - self.discount_pct)

    def __repr__(self):
        return f"Order(items={len(self.items)}, total={self.total():.2f})"
EOF

git add -A
git commit -m "refactor: clean up discount calculation"

cd ..

echo ""
echo "Test repo created at ./$REPO_DIR"
echo ""
echo "Run the agent against it:"
echo ""
echo "  python bug_investigator.py --repo ./$REPO_DIR --bug 'Order discount calculation is wrong. A 10% discount on a 100 dollar order returns -900 instead of 90. The test test_order_discount is failing.'"
echo ""
echo "  python bug_investigator.py --repo ./$REPO_DIR --bug 'UserService.get_by_email fails with KeyError even when the user exists. Registering with Alice@Example.COM and looking up alice@example.com throws KeyError.'"
echo ""
echo "  python bug_investigator.py --repo ./$REPO_DIR --bug 'top_spenders returns the lowest spenders instead of the highest. test_top_spenders is failing.'"
echo ""
echo "Or run all failing tests to see the bugs:"
echo "  cd $REPO_DIR && python -m pytest tests/ -v"
