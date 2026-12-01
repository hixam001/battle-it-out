# SPDX-License-Identifier: AGPL-3.0-only
"""Organizer assignment scope, revision, audit and receipt checks over HTTP."""
import io
import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.db import DatabaseError
from django.test import Client, TestCase

from backend.tournaments import tournaments as T
from . import tests as fixtures
from .models import AuditEvent, Identity, OrganizerAssignment, TournamentAccess


class OrganizerAssignmentAPI(TestCase):
    base = '/api/v1/tournaments/cup/organizer-assignments/'

    @classmethod
    def setUpTestData(cls):
        fixtures.FeatureAPI.setUpTestData.__func__(cls)
        cls.new_organizer = get_user_model().objects.create_user('new-organizer', email='private@example.org')
        Identity.objects.create(user=cls.new_organizer, role='organizer')

    def setUp(self):
        fixture = fixtures.FeatureAPI()
        fixture.a = self.a
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.make_cup('other-cup', fixture.now + 3000, fixture.now + 5000)
        self.rt = fixture.rt
        self.admin_session = self.browser(self.admin)

    def browser(self, user):
        client = Client(enforce_csrf_checks=True)
        client.force_login(user)
        client.csrf = client.get('/api/v1/auth/session/').json()['csrf']
        return client

    def send(self, path=None, *, client=None, method='POST', key='grant', version=1, csrf=True, **changes):
        client = client or self.admin_session
        body = {'confirm': True, 'expected_version': version, 'reason': 'Organizer scheduling', **changes}
        if method == 'POST':
            body.setdefault('organizer_user_id', str(self.new_organizer.pk))
        headers = {'Idempotency-Key': key}
        if csrf:
            headers['X-CSRFToken'] = client.csrf
        return client.generic(method, path or self.base, json.dumps(body), content_type='application/json', headers=headers)

    def test_only_an_admin_lists_assignable_organizers_without_contact_details(self):
        path = '/api/v1/admin/organizers/'
        users = get_user_model().objects
        for name, changes in (('suspended', {'is_active': False}), ('root', {'is_superuser': True})):
            Identity.objects.create(user=users.create_user(name, **changes), role='organizer')
        response = self.admin_session.get(path)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json(), {'items': [
            {'id': str(self.new_organizer.pk), 'username': 'new-organizer'},
            {'id': str(self.org.pk), 'username': 'organizer'},
        ], 'next_offset': None})
        self.assertNotIn('private@example.org', response.content.decode())
        paged = self.admin_session.get(path + '?limit=1').json()
        self.assertEqual((len(paged['items']), paged['next_offset']), (1, 1))
        self.assertEqual(self.admin_session.get(path + '?limit=1&offset=1').json()['next_offset'], None)
        for query in ('?limit=0', '?limit=201', '?offset=-1', '?role=admin', '?limit=1&limit=2'):
            self.assertEqual(self.admin_session.get(path + query).status_code, 400, query)
        for user in (self.org, self.a):
            self.assertEqual(self.browser(user).get(path).status_code, 403)
        self.assertEqual(Client().get(path).status_code, 401)

    def test_grant_revoke_and_reassign_preserve_only_current_scope(self):
        organizer = self.browser(self.new_organizer)
        tournament = '/api/v1/tournaments/cup/'
        self.assertEqual(organizer.get(tournament).status_code, 404)
        grant = self.send()
        self.assertEqual(grant.status_code, 201, grant.content)
        first = grant.json()
        record = first['assignment']
        self.assertEqual(first['access_version'], 2)
        self.assertEqual((record['assigned_by'], record['active']), (str(self.admin.pk), True))
        self.assertEqual(organizer.get(tournament).status_code, 200)
        self.assertEqual(self.send().json(), first)
        self.assertEqual(self.send(key='stale').status_code, 409)
        noop = self.send(key='noop', version=2).json()
        self.assertEqual(noop, {**first, 'audit_event_id': None})

        path = f'{self.base}{record["id"]}/'
        revoked = self.send(path, method='DELETE', key='revoke', version=2)
        self.assertEqual(revoked.status_code, 200, revoked.content)
        self.assertEqual(revoked.json()['access_version'], 3)
        self.assertFalse(revoked.json()['assignment']['active'])
        self.assertEqual(revoked.json()['assignment']['revoked_by'], str(self.admin.pk))
        self.assertIsNotNone(revoked.json()['assignment']['revoked_at'])
        self.assertEqual(self.send(path, method='DELETE', key='revoke', version=2).json(), revoked.json())
        self.assertEqual(organizer.get(tournament).status_code, 404)
        self.assertEqual(organizer.get(self.base).status_code, 404)
        noop = self.send(path, method='DELETE', key='revoke-again', version=3).json()
        self.assertEqual(noop, {**revoked.json(), 'audit_event_id': None})

        reassigned = self.send(key='reassign', version=3).json()
        self.assertEqual(reassigned['access_version'], 4)
        self.assertNotEqual(reassigned['assignment']['id'], record['id'])
        self.assertEqual(organizer.get(tournament).status_code, 200)
        self.assertEqual(OrganizerAssignment.objects.filter(user=self.new_organizer, active=True).count(), 1)
        self.assertEqual(list(AuditEvent.objects.order_by('pk').values_list('action', flat=True)),
                         ['organizer_assigned', 'organizer_revoked', 'organizer_assigned'])
        history = self.admin_session.get(self.base, {'include_revoked': 'true', 'limit': 1})
        self.assertEqual(history.json()['next_offset'], 1)
        self.assertEqual(history.json()['items'][0]['assigned_by'], None)
        self.assertNotIn('private@example.org', history.content.decode())
        self.assertNotIn('Organizer scheduling', organizer.get(self.base).content.decode())
        self.assertEqual(organizer.get(self.base, {'include_revoked': 'true'}).status_code, 403)

    def test_permissions_validation_and_foreign_assignment(self):
        organizer, participant = self.browser(self.org), self.browser(self.a)
        self.assertEqual(Client().get(self.base).status_code, 401)
        self.assertEqual(participant.get(self.base).status_code, 403)
        self.assertEqual(organizer.get(self.base.replace('/cup/', '/other-cup/')).status_code, 404)
        self.assertEqual(self.send(client=organizer).status_code, 403)
        for query in ({'limit': '0'}, {'limit': '201'}, {'offset': 'x'}, {'include_revoked': 'yes'}, {'user': '1'}):
            self.assertEqual(self.admin_session.get(self.base, query).status_code, 400, query)
        self.assertEqual(self.send(client=organizer, path=self.base.replace('/cup/', '/unknown/')).status_code, 403)
        self.assertEqual(self.send(csrf=False).status_code, 403)
        self.assertEqual(self.send(confirm=False).status_code, 400)
        self.assertEqual(self.send(assigned_by='client-value').status_code, 400)
        self.assertEqual(self.send(organizer_user_id=str(self.a.pk)).status_code, 409)
        self.assertEqual(self.send(organizer_user_id='99999999').status_code, 404)
        foreign = OrganizerAssignment.objects.create(user=self.new_organizer, tournament_id='other-cup')
        self.assertEqual(self.send(f'{self.base}{foreign.pk}/', method='DELETE').status_code, 404)
        T.delete(self.rt.tournaments, fixtures.ADM, 'other-cup', 'Fixture retired', confirm=True)
        self.assertEqual(self.send(path=self.base.replace('/cup/', '/other-cup/')).status_code, 409)
        self.assertEqual(AuditEvent.objects.count(), 0)
        self.assertFalse(TournamentAccess.objects.exists())

    def test_operator_can_revoke_but_not_grant_on_a_deleted_tournament(self):
        def provision(**options):
            call_command('provision_access', self.new_organizer.username, organizer_tournament='other-cup',
                         reason='Fixture cleanup', stdout=io.StringIO(), **options)

        provision()
        T.delete(self.rt.tournaments, fixtures.ADM, 'other-cup', 'Fixture retired', confirm=True)
        with self.assertRaises(CommandError):
            provision()
        provision(revoke=True)
        self.assertFalse(OrganizerAssignment.objects.filter(user=self.new_organizer, active=True).exists())
        self.assertEqual(TournamentAccess.objects.get(pk='other-cup').version, 3)

    def test_failed_audit_rolls_back_and_operator_changes_advance_same_revision(self):
        with patch.object(AuditEvent.objects, 'create', side_effect=DatabaseError('test audit failure')):
            with self.assertRaises(DatabaseError):
                self.send()
        self.assertFalse(OrganizerAssignment.objects.filter(user=self.new_organizer).exists())
        self.assertFalse(TournamentAccess.objects.exists())
        self.assertEqual(self.send().status_code, 201)
        call_command('provision_access', self.new_organizer.username, organizer_tournament='cup',
                     revoke=True, reason='Fixture ended', stdout=io.StringIO())
        self.assertEqual(self.admin_session.get(self.base).json()['access_version'], 3)
        self.assertEqual(self.send(key='stale', version=2).status_code, 409)
        self.assertEqual(self.send(key='new-grant', version=3).status_code, 201)
        self.assertEqual(self.send(key='new-grant', version=3, reason='Changed payload').status_code, 409)
