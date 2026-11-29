PERMISSIONS = {
    "admin": {"read", "write", "delete"},
    "editor": {"read", "write"},
    "viewer": {"read"},
}


def can(role, action):
    return action in PERMISSIONS[role]
