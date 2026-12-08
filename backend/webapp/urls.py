# SPDX-License-Identifier: AGPL-3.0-only
from django.urls import path
from backend.registration import registration as G
from . import recovery
from . import results
from . import round_actions
from . import views as V
from . import tournament_archive
from . import tournament_lifecycle
from . import deadlines
from . import qualification
from . import audit
from . import roster
from . import match_logs
from . import announcements
from . import operations
from . import assignments
from . import accounts
from . import deletion
from . import roles
from . import second_factor_api
from . import tournament_deletion
from . import staff_notifications
urlpatterns = [
    path('api/v1/health/', V.health),
    path('api/v1/ready/', V.readiness),
    path('api/v1/auth/session/', V.session), path('api/v1/auth/login/', V.login_view),
    path('api/v1/auth/logout/', V.logout_view),
    path('api/v1/auth/register/', accounts.register),
    path('api/v1/auth/verify-email/', accounts.verify_email),
    path('api/v1/auth/verify-email/resend/', accounts.resend_verification),
    path('api/v1/auth/password-reset/', recovery.request_reset),
    path('api/v1/auth/password-reset/confirm/', recovery.confirm_reset),
    path('api/v1/me/', V.profile),
    path('api/v1/me/password/', recovery.change_password),
    path('api/v1/me/second-factor/', second_factor_api.status),
    path('api/v1/me/second-factor/confirm/', second_factor_api.confirm),
    path('api/v1/roles/', roles.roles),
    path('api/v1/users/', roles.users),
    path('api/v1/users/<str:user_id>/', roles.user_detail),
    path('api/v1/users/<str:user_id>/roles/', roles.user_roles),
    path('api/v1/users/<str:user_id>/status/', roles.user_status),
    path('api/v1/me/deletion-request/', deletion.request_view),
    path('api/v1/tournaments/', tournament_lifecycle.tournaments),
    path('api/v1/organizer/approval-notices/', tournament_lifecycle.approval_notices),
    path('api/v1/staff/notifications/', staff_notifications.notices),
    path('api/v1/tournaments/<str:tid>/', tournament_lifecycle.tournament),
    path('api/v1/tournaments/<str:tid>/deletion-preview/', tournament_deletion.preview),
    path('api/v1/tournaments/<str:tid>/organizer-assignments/', assignments.assignments),
    path('api/v1/tournaments/<str:tid>/organizer-assignments/<str:aid>/', assignments.assignment),
    path('api/v1/tournaments/<str:tid>/submit-for-approval/', tournament_lifecycle.transition, {'action': 'submit-for-approval'}),
    path('api/v1/tournaments/<str:tid>/approve/', tournament_lifecycle.transition, {'action': 'approve'}),
    path('api/v1/tournaments/<str:tid>/reject/', tournament_lifecycle.transition, {'action': 'reject'}),
    path('api/v1/tournaments/<str:tid>/open-registration/', tournament_lifecycle.transition, {'action': 'open-registration'}),
    path('api/v1/dependencies/', V.dependencies), path('api/v1/admin/operations/', operations.operations),
    path('api/v1/admin/operations/matches/<str:target>/resume/', operations.recover, {'operation': 'resume'}),
    path('api/v1/admin/operations/jobs/<str:target>/revive/', operations.recover, {'operation': 'revive'}),
    path('api/v1/admin/operations/incidents/<str:target>/close/', operations.close),
    path('api/v1/admin/audit-logs/', audit.admin_audit),
    path('api/v1/admin/organizers/', assignments.organizers),
    path('api/v1/matches/<str:mid>/replay/', V.replay),
    path('api/v1/matches/<str:mid>/replay-status/', results.replay_status),
    path('api/v1/matches/<str:mid>/logs/', match_logs.match_logs),
    path('api/v1/notifications/', V.notifications),
    path('api/v1/notifications/<str:nid>/', V.notification_detail),
    path('api/v1/me/notification-preferences/', V.notification_preferences),
    path('api/v1/tournaments/<str:tid>/announcements/', announcements.publish),
    path('api/v1/tournaments/<str:tid>/analytics/', V.analytics),
    path('api/v1/tournaments/<str:tid>/analytics.csv', V.analytics_csv),
    path('api/v1/tournaments/<str:tid>/live/', V.live),
    path('api/v1/tournaments/<str:tid>/teams/<str:team>/', roster.team_profile),
    path('api/v1/tournaments/<str:tid>/teams/<str:team>/restore/', roster.restore_team),
    path('api/v1/tournaments/<str:tid>/teams/<str:team>/submissions/', V.submissions),
    path('api/v1/tournaments/<str:tid>/submissions/<str:sid>/download/', V.download),
    path('api/v1/tournaments/<str:tid>/submissions/<str:sid>/validation/', V.submission_validation),
    path('api/v1/tournaments/<str:tid>/archive/', tournament_archive.archive),
    path('api/v1/tournaments/<str:tid>/extend-deadline/', deadlines.extend_deadline),
    path('api/v1/tournaments/<str:tid>/emergency-override/', deadlines.emergency_override),
    path('api/v1/tournaments/<str:tid>/audit-logs/', audit.tournament_audit),
    path('api/v1/tournaments/<str:tid>/roster/', roster.roster),
    path('api/v1/tournaments/<str:tid>/roster/import/', roster.import_roster),
    path('api/v1/tournaments/<str:tid>/roster/spreadsheet/', roster.import_spreadsheet),
    path('api/v1/tournaments/<str:tid>/roster/report/', roster.report),
    path('api/v1/tournaments/<str:tid>/roster/<str:entry_id>/', roster.correct_entry),
    path('api/v1/tournaments/<str:tid>/invitation-codes/', roster.invitation_codes),
    path('api/v1/tournaments/<str:tid>/invitation-codes/<str:code_id>/revoke/',
         roster.change_invitation_code, {'operation': G.revoke_code}),
    path('api/v1/tournaments/<str:tid>/invitation-codes/<str:code_id>/replace/',
         roster.change_invitation_code, {'operation': G.replace_code}),
    path('api/v1/tournaments/<str:tid>/disputes/', V.disputes),
    path('api/v1/tournaments/<str:tid>/disputes/<uuid:did>/', V.dispute_detail),
    path('api/v1/tournaments/<str:tid>/dispute-notices/', V.dispute_notices),
    path('api/v1/tournaments/<str:tid>/bracket/', results.bracket),
    path('api/v1/tournaments/<str:tid>/bracket/generate/', round_actions.generate),
    path('api/v1/tournaments/<str:tid>/qualification-draw/', qualification.qualification_draw),
    path('api/v1/tournaments/<str:tid>/map-pool/', round_actions.map_pool),
    path('api/v1/tournaments/<str:tid>/rounds/<int:round_number>/start/', round_actions.start),
    path('api/v1/matches/<str:mid>/', results.match_detail),
]
