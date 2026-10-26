# knowledge/admin.py
from django.contrib import admin
from .models import ChatMessage, Document, DocumentChunk
admin.site.register(Document); admin.site.register(DocumentChunk); admin.site.register(ChatMessage)