"""Public filings for display in a person's own request list (#200).

An ownership filing says nothing about who receives each letter or whose
requests a reply settles. Never use these groups to send or match mail.
"""


DISCLOSURES = (
    ('TransUnion', '2025-12-31', 'https://www.sec.gov/Archives/edgar/data/1552033/000155203326000012/exhibit21subsidiarieslist2.htm', {
        'ca-1316': 'Trans Union LLC',
        'ca-1353': 'TransUnion Risk and Alternative Data Solutions, Inc.',
        'ca-1408': 'TransUnion Digital LLC',
        'ca-1409': 'TransUnion Interactive, Inc.',
        'ca-1410': 'Commerce Signals, Inc.',
        'ca-1411': 'iovation Inc.',
        'ca-1412': 'Drivers History Information Sales, LLC',
        'ca-1494': 'Neustar Information Services, Inc.',
        'ca-1495': 'TRUSTID, Inc.',
        'ca-1496': 'MarketShare Partners, LLC',
        'ca-1497': 'NEUSTAR IP INTELLIGENCE, INC.',
    }),
)


def for_requests(state):
    """Show only companies in this file. A reused registration number alone proves nothing."""
    requested = {r['broker'] for r in state['requests'].values()}
    groups = []
    for parent, as_of, source, listed in DISCLOSURES:
        members = {key: name for key, name in listed.items()
                   if key in requested and state['brokers'].get(key, {}).get('name') == name}
        if len(members) > 1:
            groups.append({'parent': parent, 'as_of': as_of, 'source': source, 'members': members})
    return groups
