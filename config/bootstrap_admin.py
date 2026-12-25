"""Run after migrations, before enabling public traffic."""
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

def main():
    django.setup()
    from django.contrib.auth import get_user_model
    from django.db import transaction
    User = get_user_model()
    with transaction.atomic():
        if User.objects.exists():
            print("Existing accounts detected; bootstrap skipped.")
            return
        password = os.environ.get("INITIAL_ADMIN_PASSWORD")
        if not password:
            raise RuntimeError("INITIAL_ADMIN_PASSWORD required for fresh database")
        from django.contrib.auth.models import Group
        group, _ = Group.objects.get_or_create(name="Password change required")
        user = User.objects.create_superuser(username="admin", password=password)
        user.groups.add(group)
        print("Initial administrator created; password change required before dashboard access.")

if __name__ == "__main__":
    main()
