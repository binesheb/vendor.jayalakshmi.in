from django.core.management.base import BaseCommand, CommandError
from config.audit import verify

class Command(BaseCommand):
    help = "Verify the audit HMAC chain and optionally an externally recorded sequence:digest checkpoint."
    def add_arguments(self, parser):
        parser.add_argument("--expected-head", help="Previously retained sequence:digest")
    def handle(self, *args, **options):
        expected=None
        if options["expected_head"]:
            import re
            raw=options["expected_head"]
            if not re.fullmatch(r"[0-9]{1,19}:[0-9a-f]{64}",raw):
                raise CommandError("Expected sequence followed by colon and 64 lowercase hex characters.")
            number, value=raw.split(":")
            expected=(int(number),value)
        valid,message,checkpoint=verify(expected)
        if not valid:
            raise CommandError(message)
        self.stdout.write(self.style.SUCCESS(message))
        self.stdout.write(f"{checkpoint[0]}:{checkpoint[1]}")
