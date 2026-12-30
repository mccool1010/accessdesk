HIGH_RISK  = {"contents:write", "workflows:write","administration:write", "members:write"}

# Google scopes are URLs. Docs: https://developers.google.com/identity/protocols/oauth2/scopes
GOOGLE = "https://www.googleapis.com/auth/"
GOOGLE_HIGH = {
    "https://mail.google.com/",           # full Gmail: read, send, delete
    GOOGLE + "gmail.readonly",            # read all email
    GOOGLE + "gmail.modify",
    GOOGLE + "drive",                     # every Drive file
    GOOGLE + "drive.readonly",
    GOOGLE + "cloud-platform",
}
GOOGLE_HIGH_PREFIXES = (GOOGLE + "admin.",)   # any Admin SDK scope
GOOGLE_LOW = {
    "openid", "email", "profile",
    GOOGLE + "userinfo.email",
    GOOGLE + "userinfo.profile",
    GOOGLE + "drive.file",                # only files the app itself created/opened
}


def google_risk(scope):
    if scope in GOOGLE_HIGH or scope.startswith(GOOGLE_HIGH_PREFIXES):
        return "high"
    if scope in GOOGLE_LOW:
        return "low"
    return "medium"   # unknown Google scope: never call it safe


def risk_level(scopes):
    if any(scope in HIGH_RISK for scope in scopes):
        return "high"
    google = [google_risk(scope) for scope in scopes if scope.startswith("https://") or scope in GOOGLE_LOW]
    if "high" in google:
        return "high"
    if any(scope.endswith(":write") for scope in scopes) or "medium" in google:
        return "medium"
    return "low"
