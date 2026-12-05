from rest_framework.test import APITestCase

from accounts.models import Department, Organization, User

from .models import Ticket


class TicketTests(APITestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Alpha")
        beta = Organization.objects.create(name="Beta")
        self.it = Department.objects.create(organization=self.org, name="IT")
        self.foreign_it = Department.objects.create(organization=beta, name="IT")

        self.employee = User.objects.create_user(
            username="employee", organization=self.org, department=self.it
        )
        self.peer = User.objects.create_user(username="peer", organization=self.org)
        self.agent = User.objects.create_user(
            username="agent", organization=self.org, role=User.Role.AGENT
        )
        self.foreign_agent = User.objects.create_user(
            username="foreign_agent", organization=beta, role=User.Role.AGENT
        )

    def create_ticket(self, user, **fields):
        self.client.force_authenticate(user=user)
        payload = {
            "title": "VPN issue",
            "description": "The VPN disconnects.",
            **fields,
        }
        response = self.client.post("/api/tickets/", payload, format="json")
        self.assertEqual(response.status_code, 201)
        return response.data

    def test_ticket_creation_and_visibility(self):
        created = self.create_ticket(
            self.employee,
            organization=self.foreign_agent.organization_id,
            created_by=self.peer.id,
            priority="urgent",
            status="resolved",
        )
        ticket = Ticket.objects.get(pk=created["id"])
        self.assertEqual(ticket.organization_id, self.org.id)
        self.assertEqual(ticket.created_by_id, self.employee.id)
        self.assertEqual(created["department"], self.it.id)
        self.assertEqual(created["priority"], "medium")
        self.assertEqual(created["status"], "open")
        url = f"/api/tickets/{ticket.id}/"

        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(
            self.client.patch(url, {"priority": "urgent"}, format="json").status_code,
            403,
        )

        for user in (self.peer, self.foreign_agent):
            self.client.force_authenticate(user=user)
            self.assertEqual(self.client.get("/api/tickets/").data["count"], 0)
            self.assertEqual(self.client.get(url).status_code, 404)
            self.assertEqual(self.client.get(f"{url}comments/").status_code, 404)
            self.assertEqual(
                self.client.patch(url, {"status": "in_progress"}, format="json").status_code,
                404,
            )

    def test_agent_status_updates_and_tenant_scoped_assignment(self):
        created = self.create_ticket(self.employee)
        url = f"/api/tickets/{created['id']}/"
        self.client.force_authenticate(user=self.agent)
        self.assertEqual(self.client.get("/api/tickets/").data["count"], 1)

        for fields, expected in (
            ({"assigned_to": self.foreign_agent.id}, 404),
            ({"department": self.foreign_it.id}, 404),
            ({"assigned_to": self.peer.id}, 400),
            ({"status": "resolved"}, 400),
        ):
            response = self.client.patch(url, fields, format="json")
            self.assertEqual(response.status_code, expected)

        assigned = self.client.patch(
            url,
            {"status": "in_progress", "assigned_to": self.agent.id, "priority": "high"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200)
        self.assertEqual(assigned.data["assigned_to"], self.agent.id)
        self.assertEqual(assigned.data["priority"], "high")

        resolved = self.client.patch(url, {"status": "resolved"}, format="json")
        self.assertIsNotNone(resolved.data["resolved_at"])

        reopened = self.client.patch(url, {"status": "in_progress"}, format="json")
        self.assertIsNone(reopened.data["resolved_at"])

        resolved = self.client.patch(url, {"status": "resolved"}, format="json")
        closed = self.client.patch(url, {"status": "closed"}, format="json")
        self.assertEqual(closed.data["status"], "closed")
        self.assertEqual(closed.data["resolved_at"], resolved.data["resolved_at"])
        self.assertEqual(
            self.client.patch(url, {"status": "in_progress"}, format="json").status_code,
            400,
        )

    def test_internal_notes_are_hidden_before_pagination(self):
        created = self.create_ticket(self.employee)
        url = f"/api/tickets/{created['id']}/comments/"
        self.client.force_authenticate(user=self.agent)

        note = self.client.post(
            url, {"body": "Staff only", "is_internal": True}, format="json"
        )
        self.assertEqual(note.status_code, 201)

        update = self.client.post(
            url, {"body": "We are investigating", "ai_suggested": True}, format="json"
        )
        self.assertEqual(update.status_code, 201)
        self.assertFalse(update.data["ai_suggested"])
        self.assertEqual(self.client.get(url).data["count"], 2)

        self.client.force_authenticate(user=self.employee)
        page = self.client.get(url).data
        self.assertEqual(page["count"], 1)
        self.assertEqual(page["results"][0]["body"], "We are investigating")
        self.assertEqual(
            self.client.post(
                url, {"body": "Private", "is_internal": True}, format="json"
            ).status_code,
            403,
        )
        reply = self.client.post(url, {"body": "Thanks"}, format="json")
        self.assertEqual(reply.status_code, 201)
        self.assertEqual(reply.data["author"], self.employee.id)

    def test_staff_creator_cannot_see_internal_notes_on_own_ticket(self):
        created = self.create_ticket(self.agent)
        url = f"/api/tickets/{created['id']}/comments/"

        admin = User.objects.create_user(
            username="admin", organization=self.org, role=User.Role.ADMIN
        )
        self.client.force_authenticate(user=admin)
        response = self.client.post(
            url, {"body": "Staff only", "is_internal": True}, format="json"
        )
        self.assertEqual(response.status_code, 201)

        self.client.force_authenticate(user=self.agent)
        self.assertEqual(self.client.get(url).data["count"], 0)