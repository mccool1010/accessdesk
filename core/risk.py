HIGH_RISK  = {"contents:write", "workflows:write","administration:write", "members:write"}

GOOGLE = "https://www.googleapis.com/auth/"
GOOGLE_HIGH = {
    "https://mail.google.com/",
    GOOGLE + "gmail.readonly",
    GOOGLE + "gmail.modify",
    GOOGLE + "drive",
    GOOGLE + "drive.readonly",
    GOOGLE + "cloud-platform",
}
GOOGLE_HIGH_PREFIXES = (GOOGLE + "admin.",)
GOOGLE_LOW = {
    "openid", "email", "profile",
    GOOGLE + "userinfo.email",
    GOOGLE + "userinfo.profile",
    GOOGLE + "drive.file",
}


def google_risk(scope):
    if scope in GOOGLE_HIGH or scope.startswith(GOOGLE_HIGH_PREFIXES):
        return "high"
    if scope in GOOGLE_LOW:
        return "low"
    return "medium"


def risk_level(scopes):
    if any(scope in HIGH_RISK for scope in scopes):
        return "high"
    google = [google_risk(scope) for scope in scopes if scope.startswith("https://") or scope in GOOGLE_LOW]
    if "high" in google:
        return "high"
    if any(scope.endswith(":write") for scope in scopes) or "medium" in google:
        return "medium"
    return "low"
