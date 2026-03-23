"""Unified error types for the pipeline."""


class PipelineError(Exception):
    """Base error for all pipeline operations."""


class HumanRejectError(PipelineError):
    """Human rejected the output at a review gate."""

    def __init__(self, stage: str, feedback: str = ""):
        self.stage = stage
        self.feedback = feedback
        super().__init__(f"Rejected at {stage}: {feedback}")


class ProviderError(PipelineError):
    """An AI provider call failed."""

    def __init__(self, provider: str, message: str):
        self.provider = provider
        super().__init__(f"[{provider}] {message}")


class CheckpointError(PipelineError):
    """Failed to save or load checkpoint."""
