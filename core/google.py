from urllib.parse import quote

import requests
from django.utils import timezone

from .models import AccessGrant, ConnectedApp, Employee

DIRECTORY_API = "https://admin.googleapis.com/admin/directory/v1"


def _get(url, token, params=None):
    response = requests.get(
        url,
        headers={"Authorization": f"Bearer {token}"},
        params=params,
        timeout=10,
    )
    response.raise_for_status()
    return response.json()


def fetch_users(token):
    users = []
    params = {"customer": "my_customer", "maxResults": 500}
    while True:
        data = _get(f"{DIRECTORY_API}/users", token, params)
        users.extend(data.get("users", []))
        next_page = data.get("nextPageToken")
        if not next_page:
            return users
        params = {**params, "pageToken": next_page}


def fetch_tokens(user_email, token):
    data = _get(f"{DIRECTORY_API}/users/{quote(user_email, safe='@')}/tokens", token)
    return data.get("items", [])


def save_users(organization, users):
    employees = {}
    for user in users:
        email = (user.get("primaryEmail") or "").strip()
        if not email:
            continue
        name = user.get("name", {}).get("fullName") or email
        is_active = not user.get("suspended", False)
        employee = Employee.objects.filter(organization=organization, email__iexact=email).first()
        if employee is None:
            employee = Employee(organization=organization, email=email)
        employee.name = name
        employee.is_active = is_active
        employee.full_clean()
        employee.save()
        employees[email.lower()] = employee
    return employees


def save_tokens(organization, employee, tokens):
    seen = []
    for item in tokens:
        client_id = item.get("clientId")
        if not client_id:
            continue
        app = ConnectedApp.objects.filter(
            organization=organization,
            provider=ConnectedApp.Provider.GOOGLE,
            owner=employee,
            external_id=client_id,
        ).first()
        if app is None:
            app = ConnectedApp(
                organization=organization,
                provider=ConnectedApp.Provider.GOOGLE,
                owner=employee,
                external_id=client_id,
            )
        app.name = item.get("displayText") or client_id
        app.removed_at = None
        app.full_clean()
        app.save()
        for scope in item.get("scopes", []):
            AccessGrant.objects.get_or_create(app=app, scope=scope)
        seen.append(app.id)
    return seen


def mark_removed_google(organization, seen_ids):
    gone = ConnectedApp.objects.filter(
        organization=organization,
        provider=ConnectedApp.Provider.GOOGLE,
        removed_at__isnull=True,
    ).exclude(id__in=seen_ids)
    labels = [f"{app.name} ({app.owner.email if app.owner else 'no owner'})" for app in gone]
    gone.update(removed_at=timezone.now())
    return labels


def scan(organization, users, tokens_for):
    employees = save_users(organization, users)
    seen = []
    for employee in employees.values():
        seen += save_tokens(organization, employee, tokens_for(employee.email))
    removed = mark_removed_google(organization, seen)
    return len(employees), len(seen), removed
