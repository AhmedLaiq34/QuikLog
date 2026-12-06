"""Errors that an Ask tool returns to the agent as its result text.

The message of a ToolError goes back to the model as "Error: <message>" (Phase 4 plan, section 9.1). It never
holds SQL, another shop's data or a stack trace. The tool layer (step 7) re-exports it from `qwiklog.ask.tools`.
"""


class ToolError(Exception):
    """A refusal the agent can read and act on: an unknown ref, a bad period, a future date."""


class SearchUnusable(Exception):
    """A second SQL search the guard rejected: the question ends with a clear error (Phase 4 plan, section 10.2).
    Not a ToolError, so it is not handed back to the model."""

    def __init__(self):
        super().__init__("The search could not be used.")
