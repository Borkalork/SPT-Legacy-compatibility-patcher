"""Separate ambiguous authoring choices from other static review flags.

These are observations on the bundle/inputs, not gameplay diagnoses.
Keep every original note and the overall review-required state.
"""
from collections import Counter

def is_review(note):
    return any(t in note for t in ('REVIEW','unresolved','unknown old','no unique'))

def review_kind(entry):
    notes=[n for n in entry.get('notes',()) if is_review(n)]
    if not notes:
        return None
    if entry.get('material_guard_rejected') or any(
        'INTEGRITY REJECTED' in n or 'INTEGRITY GUARD' in n for n in notes
    ):
        return 'review_blocked_bundles'
    if all(n.startswith('REVIEW custom icon camera differs from stock; intentional view possible, preserved') for n in notes):
        return 'review_preserved_icon_bundles'
    return 'review_other_bundles'

def review_counts(entries):
    counts=Counter(k for e in entries if (k:=review_kind(e)))
    return {
        'review_entries':sum(counts.values()),
        'review_blocked_bundles':counts['review_blocked_bundles'],
        'review_preserved_icon_bundles':counts['review_preserved_icon_bundles'],
        'review_other_bundles':counts['review_other_bundles'],
    }
