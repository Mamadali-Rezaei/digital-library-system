
from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsLibrarianOrSystemAdminOrReadOnly(BasePermission):
    """
    اجازه خواندن اطلاعات را می‌دهد؛
    عملیات مدیریتی فقط برای کتابدار و مدیر سیستم مجاز است.
    """

    message = "شما مجوز انجام این عملیات را ندارید."

    allowed_roles = {
        "LIBRARIAN",
        "SYSTEM_ADMIN",
    }

    def has_permission(self, request, view):

        # درخواست‌های خواندنی در این سطح مجاز هستند.
        if request.method in SAFE_METHODS:
            return True

        # کاربر احراز هویت‌نشده اجازه عملیات مدیریتی ندارد.
        if not request.user or not request.user.is_authenticated:
            return False

        # نقش کاربر برای بررسی مجوز دریافت می‌شود.
        user_role = getattr(request.user, "role", None)

        if not user_role:
            return False

        # فقط کتابدار و مدیر سیستم مجاز به عملیات مدیریتی هستند.
        return user_role.code in self.allowed_roles
