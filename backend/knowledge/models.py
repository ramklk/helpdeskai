from django.conf import settings
from django.db import models

from accounts.models import Department, Organization


class Document(models.Model):
    """A source file in the knowledge base.

    access_level decides who may get answers from it:
      public     - everyone in the organization
      department - only members of `department`
      restricted - admins and agents only
    """

    class Access(models.TextChoices):
        PUBLIC = "public", "Whole organization"
        DEPARTMENT = "department", "Department only"
        RESTRICTED = "restricted", "Admins and agents only"

    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Uploaded"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=300)
    file = models.FileField(upload_to="documents/%Y/%m/")
    access_level = models.CharField(max_length=20, choices=Access.choices, default=Access.PUBLIC)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UPLOADED)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title


class DocumentChunk(models.Model):
    """A passage of a document. Embeddings are filled in by the ingestion pipeline (step 2)."""
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    chunk_index = models.PositiveIntegerField()
    page = models.PositiveIntegerField(null=True, blank=True)
    text = models.TextField()
    embedding = models.JSONField(null=True, blank=True)

    class Meta:
        unique_together = ("document", "chunk_index")
        ordering = ["document_id", "chunk_index"]


class ChatMessage(models.Model):
    """One turn of the assistant conversation, with the citations used."""

    class Sender(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_messages")
    sender = models.CharField(max_length=10, choices=Sender.choices)
    content = models.TextField()
    citations = models.JSONField(default=list, blank=True)
    feedback = models.SmallIntegerField(null=True, blank=True)  # 1 helpful, -1 not helpful
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]