"""Add tasks that were completed before the archive existed. Safe to run on every start."""

from django.core.management.base import BaseCommand

from apps.tasks.archive import archive_task
from apps.tasks.models import ReviewDecision, Signature, Task, TaskStatus


class Command(BaseCommand):
    help = "Avval bajarilgan topshiriqlarni arxivga qo'shadi."

    def handle(self, *args, **options):
        tasks = Task.objects.filter(status=TaskStatus.COMPLETED, archive__isnull=True).select_related(
            "direction", "mahalla", "organization", "executor", "creator", "batch"
        )
        count = 0
        for task in tasks.iterator(chunk_size=200):
            final = task.signatures.filter(stage=Signature.Stage.FINAL).order_by("-signed_at").first()
            archive_task(
                task,
                approver=final.signer if final else None,
                approver_name=final.signer_name if final else "Tizim",
                source=ReviewDecision.Source.HUMAN if final else ReviewDecision.Source.SYSTEM,
                summary="",
            )
            count += 1
        self.stdout.write(f"Arxivga qo'shildi: {count}")
