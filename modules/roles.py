from typing import Set


DEFAULT_ROLE_PERMISSIONS = {
    'owner': {'ban', 'kick', 'mute', 'unmute', 'set_settings', 'manage_roles'},
    'admin': {'ban', 'kick', 'mute', 'unmute', 'set_settings'},
    'mod': {'mute', 'unmute', 'warn'},
}


def parse_permissions(perm_str: str) -> Set[str]:
    if not perm_str:
        return set()
    return set(p.strip() for p in perm_str.split(',') if p.strip())


def permissions_to_str(perms: Set[str]) -> str:
    return ','.join(sorted(perms))


def role_allows(db, chat_id: int, role_name: str, permission: str) -> bool:
    # check DB-defined role first
    perms_str = db.get_role_permissions(chat_id, role_name)
    if perms_str:
        perms = parse_permissions(perms_str)
        return permission in perms
    # fallback to defaults
    defaults = DEFAULT_ROLE_PERMISSIONS.get(role_name.lower())
    if defaults:
        return permission in defaults
    return False
