# Convenience import module; the canonical model declarations are in automation.py.
from app.models.automation import (
    AutomationTemplate, AutomationWorkflow, AutomationExecution,
    AutomationExecutionStep, AutomationEventOutbox, AutomationAuditLog,
)

__all__ = [
    "AutomationTemplate", "AutomationWorkflow", "AutomationExecution",
    "AutomationExecutionStep", "AutomationEventOutbox", "AutomationAuditLog",
]
