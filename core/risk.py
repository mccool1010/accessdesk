HIGH_RISK  = {"contents:write", "workflows:write","administration:write", "members:write"}

def risk_level(scopes):
    if any(scope in HIGH_RISK for scope in scopes):
        return "high"
    if any(scope.endswith(":write") for scope in scopes):
        return "medium"
    return "low"