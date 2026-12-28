"""Revision seals for index-coded assessment drafts.

A bank edit can reverse the meaning of an index without changing its ID. A
method edit can change the interpretation of a score. A canonical representation
and normalized ASTs make revision drift visible in CI and fail closed at import.
The digests are compatibility guards, NOT cryptographic signatures of user data.
"""
import ast
from dataclasses import asdict
import hashlib
import inspect
import json
from typing import get_args

import assessment as assess
import assessment_catalog as bank


def _sha(document) -> str:
    return hashlib.sha256(json.dumps(document, ensure_ascii=False,
        separators=(',', ':'), sort_keys=True).encode('utf-8')).hexdigest()


def bank_digest() -> str:
    # Keep authored ordering of *every* map and option. Sorting keys of an
    # individual dataclass object does not hide reordered questions/choices.
    return _sha({"capabilities": [(id,asdict(item)) for id,item in bank.CAPABILITIES.items()],
                 "behavior_options": bank.BEHAVIOR_OPTIONS,
                 "samples": [(id,asdict(item)) for id,item in bank.SAMPLES.items()]})


def canonical_rules(source: str):
    """Normalize common Python 3.10+ AST fields (no source positions or comments).

    Python 3.12 added type_params to definitions; an empty field carries no
    meaning. Nonempty type parameters are retained. The source subset here
    uses only syntax common to 3.10+. No bytecode or library repr is hashed.
    """
    def normalize(node):
        if isinstance(node, ast.AST):
            return [type(node).__name__, {key: normalize(value) for key,value in ast.iter_fields(node)
                    if not (key == "type_params" and not value)}]
        if isinstance(node, list):
            return [normalize(item) for item in node]
        return node
    return normalize(ast.parse(source, feature_version=(3, 10)))


def _bounds(annotation):
    # Inspect the actual numerical restrictions without FieldInfo.__repr__.
    field = get_args(annotation)[1]
    result = {}
    for item in field.metadata:
        for key in ('ge', 'gt', 'le', 'lt'):
            if hasattr(item,key):
                result[key] = getattr(item,key)
    return result


def method_digest() -> str:
    # Include evidence counting/check rules and exercise recommendation order;
    # source formatting/comments alone should not force a new draft revision.
    # This conservative seal must be extended if relevant rules move to other
    # modules. A deliberate compatibility review is still required on changes.
    symbols=(assess.AssessmentAnswers, assess.Evidence, assess.collect_evidence,
             assess._explain_primary, assess._practice_options, assess.evaluate_assessment)
    return _sha({"rules": [canonical_rules(inspect.getsource(item))
                       for item in symbols],
                 "behavior_bounds": _bounds(assess.BehaviorLevel), "choice_bounds": _bounds(assess.SampleChoice),
                 "support_labels": assess.SUPPORT_LABELS, "report_limit": assess.REPORT_LIMIT,
                 "duties": list(bank.DUTIES.items())})


BANK_SEALS = {"work-samples.v2": "6fa9ca74f33122b4bae712f2b4fa9abe17c9ff32c0b0f8d14295f6567a6732f0"}
METHOD_SEALS = {"evidence.v2": "6b8ad5f621fe6cfa533294e89fbbf67fa2a6b42012dbca5e5c8cca25bae33e21"}


def verify_revision() -> bool:
    try:
        return (BANK_SEALS.get(assess.BANK_VERSION) == bank_digest()
                and METHOD_SEALS.get(assess.METHOD_VERSION) == method_digest())
    except (OSError, TypeError, SyntaxError, AttributeError, IndexError, ValueError):
        return False  # no source / unsupported inspection: no automatic resume


_SEALED = verify_revision()  # import once, before serving a request


def sealed_revision() -> bool:
    return _SEALED
