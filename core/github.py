import requests
from .models import ConnectedApp , AccessGrant
from django.utils import timezone



def fetch_installations(org, token):
    response = requests.get(
        f"https://api.github.com/orgs/{org}/installations",
        headers={"Authorization": f"Bearer {token}", "Accept": f"application/vnd.github+json"},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["installations"]
def save_installations(organization , installations):
    for install in installations:
        app = ConnectedApp.objects.filter(
            organization=organization,
            provider=ConnectedApp.Provider.GITHUB,
            name=install["app_slug"],
        ).first()
        if app is None:
            app = ConnectedApp(
                organization=organization,
                provider=ConnectedApp.Provider.GITHUB,
                name=install["app_slug"],
            )
        app.installation_id = install["id"]
        app.removed_at = None
        app.full_clean()
        app.save()
        for permission, level in install["permissions"].items():
            AccessGrant.objects.get_or_create(app=app, scope=f"{permission}:{level}")
    return len(installations)
def installation_settings_url(github_org, installation_id):
    if installation_id is None:
        return None
    return f"https://github.com/organizations/{github_org}/settings/installations/{installation_id}"

def mark_removed(organization, installations):
    current = {install["app_slug"] for install in installations }
    gone = ConnectedApp.objects.filter(
        organization=organization,
        provider=ConnectedApp.Provider.GITHUB,
        removed_at__isnull=True,
    ).exclude(name__in=current)
    names = [app.name for app in gone]
    gone.update(removed_at=timezone.now())
    return names