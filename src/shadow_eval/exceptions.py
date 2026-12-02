"""Project exceptions."""


class ShadowEvalError(Exception):
    """Base class for expected, user-facing errors."""


class AdapterError(ShadowEvalError):
    """An input file could not be parsed into actions."""


class ConfigError(ShadowEvalError):
    """A policy, threshold or normaliser configuration is invalid."""


class JudgeError(ShadowEvalError):
    """A judge could not produce an answer."""


class ReportError(ShadowEvalError):
    """A report could not be rendered."""


class ExperimentalWarning(UserWarning):
    """The caller is using an unverified, best-effort adapter path."""
