from scripts.requirement_witness_audit import cover_requirements, eligible_witness


def test_uncovered_requirements_are_not_claimed_by_greedy_selection():
    candidates = [dict(implementation='a', requirements=['R1', 'R2']),
                  dict(implementation='b', requirements=['R2']),
                  dict(implementation='c', requirements=['R3'])]
    selected, missing = cover_requirements(candidates, ['R1', 'R2', 'R3', 'R4'])
    assert [r['implementation'] for r in selected] == ['a', 'c']
    assert missing == ['R4']


def test_failed_controls_or_nonsemantic_failures_never_count_as_witnesses():
    row = dict(role='known_bad_fixture', status='assertion_rejection', plausible=True,
               requirement_assertions={'R1': ['security_test']})
    assert eligible_witness(row, True)
    assert not eligible_witness(row, False)
    for changes in [dict(role='reference_control'), dict(plausible=False),
                    dict(status='collection_rejection'), dict(status='infrastructure_error'),
                    dict(status='non_security_rejection'), dict(requirement_assertions={})]:
        assert not eligible_witness(dict(row, **changes), True)
