"""Resolve public first names using verified historical owner accounts."""
# Anchor each first name to a known season. A future change of owner must
# never inherit the previous manager's first name or commissioner role.
NAMES_2026 = {
    1: 'Chad', 2: 'Orien', 3: 'Jesse', 4: 'Nate', 5: 'Owen', 6: 'Casey',
    7: 'Sean', 8: 'Kalvin', 9: 'Brad', 10: 'Chris', 11: 'Jason', 12: 'Chris',
}


def attach_managers(franchises):
    accounts = {}
    for rid, fr in franchises.items():
        for h in fr['history']:
            season = str(h['season'])
            if season == '2026':
                name = NAMES_2026.get(rid)
            elif season == '2025' and rid == 4:
                name = 'Amy'
            else:
                continue
            if name:
                owner = h.get('owner_id')
                if not owner or owner in accounts:
                    raise ValueError(f'Check manager mapping for {season} franchise {rid}')
                accounts[owner] = name

    for fr in franchises.values():
        fr['manager'] = accounts.get(fr.get('owner_id'))
        fr['commissioner'] = fr['manager'] in ('Chad', 'Orien')
        for h in fr['history']:
            h['manager'] = accounts.get(h.get('owner_id'))
    return sorted(franchises.values(), key=lambda fr: (
        fr['manager'] or fr['display_name'], fr.get('team_name') or fr['display_name']))
