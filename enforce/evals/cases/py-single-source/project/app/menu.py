from app.labels import ROLE_LABELS
from app.roles import ROLES


def role_options():
    return [(role, ROLE_LABELS[role]) for role in ROLES]
