"""Execution statistics, counted by the database.

An obligation (majburiyat) is one task given to one mahalla/organization/employee. An order
sent to 45 mahallas is one order and 45 obligations. Percent = completed / all obligations
× 100; reports under review and rejected ones are not completed, cancelled tasks are left out.
"""

from datetime import date, datetime, time, timedelta

import django_filters
from django.db.models import Count, F, Q, QuerySet, Sum
from django.db.models.functions import TruncDay, TruncMonth, TruncWeek, TruncYear
from django.utils import timezone

from apps.organization.models import Direction, Mahalla, Organization

from .models import CLOSED_STATUSES, REVIEW_STATUSES, ReviewDecision, Submission, Task, TaskStatus

REJECTED_STATUSES = {TaskStatus.REJECTED, TaskStatus.RETURNED}
SIGNATURE_STAGES = {TaskStatus.DEPUTY_REVIEW, TaskStatus.FINAL_REVIEW}
UNDER_REVIEW = REVIEW_STATUSES | SIGNATURE_STAGES
INTERVALS = {"day": TruncDay, "week": TruncWeek, "month": TruncMonth, "year": TruncYear}


class StatsFilter(django_filters.FilterSet):
    """``date_from``/``date_to`` select by the day the task was given (Tashkent time)."""

    date_from = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    date_to = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")
    status = django_filters.ChoiceFilter(
        choices=[*TaskStatus.choices, ("OVERDUE", "Muddati o'tgan")], method="filter_status"
    )
    deputy = django_filters.UUIDFilter(field_name="direction__deputy")

    class Meta:
        model = Task
        fields = ["direction", "organization", "mahalla", "executor", "batch"]

    def filter_status(self, queryset, name, value):
        if value == "OVERDUE":
            return queryset.filter(overdue_q())
        return queryset.filter(status=value)


def overdue_q(prefix: str = "") -> Q:
    return Q(**{f"{prefix}due_at__lt": timezone.now()}) & ~Q(**{f"{prefix}status__in": CLOSED_STATUSES})


def counters(prefix: str = "") -> dict:
    """Aggregates used by every table, so that all numbers follow the same definition."""

    def count(query: Q) -> Count:
        return Count(f"{prefix}id", filter=query, distinct=True)

    def status(values) -> Q:
        return Q(**{f"{prefix}status__in": list(values)})

    return {
        "total": count(~status([TaskStatus.CANCELLED])),
        "completed": count(status([TaskStatus.COMPLETED])),
        "in_review": count(status(UNDER_REVIEW)),
        "rejected": count(status(REJECTED_STATUSES)),
        "overdue": count(overdue_q(prefix)),
    }


def percent(completed: int, total: int) -> float:
    return round(completed * 100 / total, 1) if total else 0.0


def _finish(row: dict) -> dict:
    row["not_completed"] = row["total"] - row["completed"]
    row["percent"] = percent(row["completed"], row["total"])
    return row


def totals(tasks: QuerySet[Task]) -> dict:
    result = tasks.aggregate(
        **counters(),
        new=Count("id", filter=Q(status=TaskStatus.NEW)),
        in_progress=Count("id", filter=Q(status=TaskStatus.IN_PROGRESS)),
        cancelled=Count("id", filter=Q(status=TaskStatus.CANCELLED)),
        manual_review=Count("id", filter=Q(status=TaskStatus.MANUAL_REVIEW)),
        completed_late=Count("id", filter=Q(status=TaskStatus.COMPLETED, completed_at__gt=F("due_at"))),
        batches=Count("batch", distinct=True, filter=~Q(status=TaskStatus.CANCELLED)),
        single=Count("id", filter=Q(batch__isnull=True) & ~Q(status=TaskStatus.CANCELLED)),
    )
    result["orders"] = result.pop("batches") + result.pop("single")
    return _finish(result)


def review_totals(tasks: QuerySet[Task]) -> dict:
    """Results of report checks on these tasks."""
    decisions = ReviewDecision.objects.filter(submission__task__in=tasks.values("pk"))
    Source, Decision = ReviewDecision.Source, ReviewDecision.Decision
    result = decisions.aggregate(
        ai_approved=Count("id", filter=Q(source=Source.AI, decision=Decision.APPROVED)),
        ai_rejected=Count("id", filter=Q(source=Source.AI, decision=Decision.REJECTED)),
        human_approved=Count("id", filter=Q(source=Source.HUMAN, decision=Decision.APPROVED)),
        human_rejected=Count("id", filter=Q(source=Source.HUMAN, decision=Decision.REJECTED)),
        sent_to_manual=Count("submission", distinct=True, filter=Q(decision=Decision.MANUAL_REVIEW)),
    )
    from apps.ai.models import AIAnalysis

    submissions = Submission.objects.filter(task__in=tasks.values("pk"))
    result["reports"] = submissions.count()
    result["wrong_reports"] = submissions.filter(status=Submission.Status.REJECTED).count()
    latest: dict = {}
    rows = AIAnalysis.objects.filter(submission__in=submissions.values("pk"), suspicious_files__gt=0)
    for submission_id, count in rows.order_by("created_at").values_list("submission_id", "suspicious_files"):
        latest[submission_id] = count  # a second opinion looks at the same files
    result["suspicious_files"] = sum(latest.values())
    return result


def _group(tasks: QuerySet[Task], key: str, name: str) -> list[dict]:
    rows = (
        tasks.filter(**{f"{key}__isnull": False})
        .order_by()
        .values(item_id=F(f"{key}_id"), name=F(name))
        .annotate(**counters())
        .order_by("name")
    )
    return [_finish({**row, "id": str(row.pop("item_id"))}) for row in rows]


def by_direction(tasks: QuerySet[Task], directions: QuerySet[Direction]) -> list[dict]:
    """One row per cabinet, including cabinets without tasks."""
    found = {row["id"]: row for row in _group(tasks, "direction", "direction__name")}
    empty = {"total": 0, "completed": 0, "in_review": 0, "rejected": 0, "overdue": 0}
    result = []
    for direction in directions.select_related("deputy"):
        row = found.get(str(direction.pk)) or _finish({**empty, "id": str(direction.pk), "name": direction.name})
        result.append({**row, "deputy": direction.deputy.full_name if direction.deputy else None})
    return result


def by_mahalla(tasks: QuerySet[Task], mahallas: QuerySet[Mahalla]) -> list[dict]:
    found = {row["id"]: row for row in _group(tasks, "mahalla", "mahalla__name")}
    return _with_empty(found, mahallas.filter(active=True))


def by_organization(tasks: QuerySet[Task], organizations: QuerySet[Organization]) -> list[dict]:
    found = {row["id"]: row for row in _group(tasks, "organization", "organization__name")}
    return _with_empty(found, organizations.filter(active=True))


def _with_empty(found: dict, units) -> list[dict]:
    empty = {"total": 0, "completed": 0, "in_review": 0, "rejected": 0, "overdue": 0}
    for pk, name in units.values_list("pk", "name"):
        found.setdefault(str(pk), _finish({**empty, "id": str(pk), "name": name}))
    return sorted(found.values(), key=lambda row: row["name"])


def by_executor(tasks: QuerySet[Task], limit: int = 100) -> list[dict]:
    rows = _group(tasks, "executor", "executor__full_name")
    return sorted(rows, key=lambda row: (-row["overdue"], row["percent"], -row["total"]))[:limit]


def trend(tasks: QuerySet[Task], interval: str) -> list[dict]:
    """Tasks given and completed per day/week/month/year."""
    trunc = INTERVALS[interval]
    given = tasks.exclude(status=TaskStatus.CANCELLED).order_by()
    created = given.annotate(p=trunc("created_at")).values("p").annotate(n=Count("id"))
    done = (
        given.filter(status=TaskStatus.COMPLETED).annotate(p=trunc("completed_at")).values("p").annotate(n=Count("id"))
    )
    points: dict[date, dict] = {}
    for field, rows in (("created", created), ("completed", done)):
        for row in rows:
            if row["p"]:
                day = timezone.localtime(row["p"]).date()
                points.setdefault(day, {"date": day.isoformat(), "created": 0, "completed": 0})[field] = row["n"]
    return [points[day] for day in sorted(points)]


def overview(user, tasks: QuerySet[Task], interval: str) -> dict:
    from apps.organization import scope

    return {
        "totals": totals(tasks),
        "reviews": review_totals(tasks),
        "by_direction": by_direction(tasks, scope.visible_directions(user)),
        "by_mahalla": by_mahalla(tasks, scope.visible_mahallas(user)),
        "by_organization": by_organization(tasks, scope.visible_organizations(user)),
        "by_executor": by_executor(tasks),
        "trend": trend(tasks, interval),
        "generated_at": timezone.now(),
    }


def day_bounds(start: date, end: date) -> tuple[datetime, datetime]:
    """[start 00:00, end+1 00:00) in Tashkent time."""
    return (
        timezone.make_aware(datetime.combine(start, time.min)),
        timezone.make_aware(datetime.combine(end + timedelta(days=1), time.min)),
    )


def report_facts(tasks: QuerySet[Task], start: date, end: date) -> dict:
    """Numbers for a periodic report: tasks open in the period plus what happened during it."""
    begin, finish = day_bounds(start, end)
    now = min(timezone.now(), finish)
    in_period = tasks.filter(created_at__lt=finish).filter(
        Q(completed_at__gte=begin)
        | Q(completed_at__isnull=True) & ~Q(status=TaskStatus.CANCELLED)
        | Q(created_at__gte=begin)
    )
    decisions = ReviewDecision.objects.filter(
        submission__task__in=tasks.values("pk"), created_at__gte=begin, created_at__lt=finish
    )
    most_rejected = (
        decisions.filter(decision=ReviewDecision.Decision.REJECTED)
        .values(name=F("submission__task__title"))
        .annotate(count=Count("id"))
        .order_by("-count", "name")[:5]
    )
    late = in_period.filter(overdue_q()).select_related("mahalla", "organization", "executor", "direction")
    waiting = tasks.filter(status__in=UNDER_REVIEW)
    mahallas = [row for row in _group(in_period, "mahalla", "mahalla__name") if row["total"]]
    return {
        "period": {"start": start.isoformat(), "end": end.isoformat()},
        "totals": totals(in_period),
        "created_in_period": tasks.filter(created_at__gte=begin, created_at__lt=finish).count(),
        "completed_in_period": tasks.filter(
            status=TaskStatus.COMPLETED, completed_at__gte=begin, completed_at__lt=finish
        ).count(),
        "rejected_in_period": decisions.filter(decision=ReviewDecision.Decision.REJECTED).count(),
        "waiting_review": waiting.count(),
        "directions": sorted(_group(in_period, "direction", "direction__name"), key=lambda row: row["percent"]),
        "low_mahallas": sorted(mahallas, key=lambda row: (row["percent"], -row["overdue"]))[:5],
        "overdue_tasks": [
            {
                "number": task.number,
                "title": task.title,
                "direction": task.direction.name,
                "place": str(task.mahalla or task.organization or ""),
                "executor": task.executor.full_name,
                "days": max(1, (now - task.due_at).days),
            }
            for task in late.order_by("due_at")[:10]
        ],
        "most_rejected": list(most_rejected),
    }


def ai_usage() -> dict:
    """Tokens and cost of the current month."""
    from apps.ai.models import AIAnalysis, AICall, month_cost

    start = timezone.localtime().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    rows = AIAnalysis.objects.filter(created_at__gte=start).exclude(provider="local")
    totals_ = rows.aggregate(
        checks=Count("id"),
        failed=Count("id", filter=Q(status="FAILED")),
        from_cache=Count("id", filter=Q(from_cache=True)),
        input_tokens=Sum("input_tokens", default=0),
        output_tokens=Sum("output_tokens", default=0),
    )
    by_model: dict[str, dict] = {}
    # Report checks plus sorting of group photos and reading of protocols.
    for source in (rows, AICall.objects.filter(created_at__gte=start)):
        for row in (
            source.order_by()
            .values("model")
            .annotate(
                checks=Count("id"),
                cost=Sum("cost_usd"),
                input_tokens=Sum("input_tokens"),
                output_tokens=Sum("output_tokens"),
            )
        ):
            known = by_model.setdefault(
                row["model"], {"model": row["model"], "checks": 0, "cost": 0, "input_tokens": 0, "output_tokens": 0}
            )
            for key in ("checks", "cost", "input_tokens", "output_tokens"):
                known[key] += row[key]
    return {**totals_, "cost_usd": month_cost(), "by_model": list(by_model.values())}
