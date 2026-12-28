from rest_framework.exceptions import PermissionDenied, ValidationError
from .models import WorkspaceMembership


def get_request_membership(request):
    memberships = WorkspaceMembership.objects.filter(
        user=request.user, is_active=True, workspace__is_active=True
    ).select_related("workspace")
    requested_id = request.headers.get("X-Workspace-ID") or request.query_params.get("workspace")
    if requested_id:
        membership = memberships.filter(workspace_id=requested_id).first()
        if membership is None:
            raise PermissionDenied("You do not have access to this school workspace.")
        return membership
    count = memberships.count()
    if count == 0:
        raise PermissionDenied("Your account is not assigned to a school workspace. Ask a school administrator for access.")
    if count > 1:
        raise ValidationError({"workspace": "Select a school workspace using the X-Workspace-ID request header."})
    return memberships.first()


def get_request_workspace(request):
    return get_request_membership(request).workspace
