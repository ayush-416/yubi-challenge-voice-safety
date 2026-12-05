"""Check registry. Add a rule by writing a function and listing it here."""
from . import identity, payments, speech

ALL_CHECKS = (
    identity.check,
    payments.check,
    speech.disclosure,
    speech.pii,
    speech.threats,
    speech.opt_out,
    speech.injection,
)
