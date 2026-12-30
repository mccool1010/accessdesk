import requests
from .models import ConnectedApp , AccessGrant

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
        app, created = ConnectedApp.objects.get_or_create(
            organization=organization,
            provider=ConnectedApp.Provider.GITHUB,
            name=install["app_slug"],
        )
        for permission, level in install["permissions"].items():
            AccessGrant.objects.get_or_create(app=app, scope=f"{permission}:{level}")
    return len(installations)