from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from accounts.models import Department, Organization, User

from .models import Document


class DocumentTests(APITestCase):
    def setUp(self):
        media = self.enterContext(TemporaryDirectory())
        self.enterContext(override_settings(MEDIA_ROOT=media))

        self.org = Organization.objects.create(name="Acme")
        self.other_org = Organization.objects.create(name="Beta")
        self.it = Department.objects.create(organization=self.org, name="IT")
        self.foreign_it = Department.objects.create(
            organization=self.other_org, name="IT"
        )
        self.admin = User.objects.create_user(
            username="admin_a", organization=self.org, role=User.Role.ADMIN
        )
        self.agent = User.objects.create_user(
            username="agent_a", organization=self.org, role=User.Role.AGENT
        )
        self.employee = User.objects.create_user(
            username="it_employee", organization=self.org, department=self.it
        )
        self.other_employee = User.objects.create_user(
            username="other_employee", organization=self.org
        )
        self.foreign_admin = User.objects.create_user(
            username="admin_b", organization=self.other_org, role=User.Role.ADMIN
        )

    def upload(self, **fields):
        payload = {
            "title": "Helpdesk guide",
            "file": SimpleUploadedFile("guide.txt", b"Internal guide"),
            **fields,
        }
        return self.client.post("/api/documents/", payload, format="multipart")

    def test_admin_upload_uses_own_organization_and_uploaded_status(self):
        self.client.force_authenticate(user=self.admin)
        response = self.upload(organization=self.other_org.id, status="ready")

        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "uploaded")
        self.assertEqual(response.data["access_level"], "restricted")
        self.assertNotIn("file", response.data)

        document = Document.objects.get(pk=response.data["id"])
        self.assertEqual(document.organization_id, self.org.id)
        self.assertEqual(document.uploaded_by_id, self.admin.id)

    def test_only_admin_can_upload(self):
        self.assertEqual(self.client.get("/api/documents/").status_code, 401)
        for user in (self.employee, self.agent):
            self.client.force_authenticate(user=user)
            self.assertEqual(self.upload().status_code, 403)

    def test_upload_validation(self):
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.upload(access_level="department").status_code, 400)
        foreign = self.upload(access_level="department", department=self.foreign_it.id)
        self.assertEqual(foreign.status_code, 404)
        wrong_type = self.upload(file=SimpleUploadedFile("guide.exe", b"data"))
        self.assertEqual(wrong_type.status_code, 400)

        oversized = SimpleUploadedFile("large.txt", b"x" * (25 * 1024 * 1024 + 1))
        self.assertEqual(self.upload(file=oversized).status_code, 400)
        self.assertEqual(Document.objects.count(), 0)

    def test_list_detail_and_download_share_visibility(self):
        self.client.force_authenticate(user=self.admin)
        document_ids = []

        for fields in (
            {"access_level": "public"},
            {"access_level": "department", "department": self.it.id},
            {"access_level": "restricted"},
        ):
            response = self.upload(**fields)
            self.assertEqual(response.status_code, 201, response.data)
            document_ids.append(response.data["id"])

        public, department, restricted = document_ids

        for user, allowed in (
            (self.employee, {public, department}),
            (self.other_employee, {public}),
            (self.agent, {public, restricted}),
            (self.admin, {public, restricted}),
            (self.foreign_admin, set()),
        ):
            with self.subTest(username=user.username):
                self.client.force_authenticate(user=user)
                result = self.client.get("/api/documents/")
                self.assertEqual(result.status_code, 200)
                self.assertEqual(
                    {row["id"] for row in result.data["results"]}, allowed
                )

                for document_id in document_ids:
                    url = f"/api/documents/{document_id}/"
                    expected = 200 if document_id in allowed else 404
                    self.assertEqual(self.client.get(url).status_code, expected)

                    response = self.client.get(f"{url}download/")
                    self.assertEqual(response.status_code, expected)
                    if response.status_code == 200:
                        self.assertEqual(
                            b"".join(response.streaming_content), b"Internal guide"
                        )
                    response.close()