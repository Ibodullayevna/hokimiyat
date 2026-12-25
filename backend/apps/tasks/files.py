"""Short-lived signed download links for stored files.

Browsers cannot attach the JWT header to <iframe src>, <img src> or plain links,
so the API returns URLs that carry a signed, expiring token instead. A link is
only produced for a user who can already see the file through the API.
"""

import mimetypes

from django.core import signing
from django.http import FileResponse, Http404
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.utils.http import content_disposition_header
from django.views.decorators.clickjacking import xframe_options_exempt
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import permissions
from rest_framework.views import APIView

SALT = "hokimiyat.files"
MAX_AGE = 60 * 60  # seconds
KINDS = {"doc", "doc-original", "inbox", "portfolio"}


def signed_url(request, kind: str, pk) -> str:
    token = signing.dumps({"k": kind, "id": str(pk)}, salt=SALT, compress=True)
    path = reverse("file-download", kwargs={"token": token})
    return request.build_absolute_uri(path) if request else path


def _resolve(kind: str, pk: str):
    from .models import InboxDocument, TaskDocument

    if kind == "doc":
        document = TaskDocument.objects.filter(pk=pk).first()
        return (document.file, document.name) if document else (None, None)
    if kind == "doc-original":
        document = TaskDocument.objects.filter(pk=pk).first()
        return (document.original_file, f"original-{document.name}") if document else (None, None)
    if kind == "inbox":
        item = InboxDocument.objects.filter(pk=pk).first()
        return (item.file, item.name) if item else (None, None)
    if kind == "portfolio":
        from apps.monitoring.models import Portfolio

        item = Portfolio.objects.select_related("task").filter(pk=pk).exclude(file="").first()
        return (item.file, item.name) if item else (None, None)
    return None, None


# PDFs are shown in an <iframe> by the web app, so this view must be frameable.
@method_decorator(xframe_options_exempt, name="dispatch")
class FileDownloadView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(
        tags=["documents"],
        summary="Imzolangan havola orqali faylni yuklab olish",
        parameters=[OpenApiParameter("download", bool, description="true — saqlash oynasi bilan")],
        responses={(200, "application/octet-stream"): bytes},
        auth=[],
    )
    def get(self, request, token: str):
        try:
            payload = signing.loads(token, salt=SALT, max_age=MAX_AGE)
        except signing.BadSignature as exc:
            raise Http404("Havola eskirgan yoki noto'g'ri.") from exc
        if payload.get("k") not in KINDS:
            raise Http404
        field, name = _resolve(payload["k"], payload.get("id", ""))
        if not field:
            raise Http404
        content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        response = FileResponse(field.open("rb"), content_type=content_type)
        as_attachment = request.query_params.get("download") in {"1", "true"}
        response["Content-Disposition"] = content_disposition_header(as_attachment, name)
        response["Cache-Control"] = "private, max-age=600"
        response["X-Content-Type-Options"] = "nosniff"
        # Let the frontend embed PDFs/images from another origin in dev.
        response["Cross-Origin-Resource-Policy"] = "cross-origin"
        return response
