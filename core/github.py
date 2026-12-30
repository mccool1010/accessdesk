import requests

def fetch_installations(org, token):
    response = requests.get(
        f"https://api.github.com/orgs/{org}/installations",
        headers={"Authorization": f"Bearer {token}", "Accept": f"application/vnd.github+json"},
        timeout=10,
    )
    response.raise_for_status()
    return response.json()["installations"]