import re
import logging
from sqlalchemy.orm import Session
from app.config import settings
from app.db.models import RecommendedAction
from app.utils.audit import log_tool_call

logger = logging.getLogger("infraagent.safety")

class SecurityException(Exception):
    pass

class ToolSafetyValidator:
    @staticmethod
    def validate_namespace(namespace: str):
        if namespace not in settings.ALLOWED_NAMESPACES:
            raise SecurityException(
                f"Access denied: Namespace '{namespace}' is not in the allowed list: {settings.ALLOWED_NAMESPACES}"
            )

    @staticmethod
    def prevent_command_injection(command_str: str):
        # Allow only safe characters for kubernetes resource operations
        # Unsafe operators: ;, &, |, `, $, >, <, \n
        unsafe_pattern = re.compile(r"[;&|`$><\n]")
        if unsafe_pattern.search(command_str):
            raise SecurityException(
                f"Command block blocked: Command '{command_str}' contains forbidden shell characters."
            )

    @staticmethod
    def check_mutation_approval(db: Session, incident_id: str, tool_name: str, resource_name: str) -> bool:
        """
        Ensures that a mutation action has been explicitly approved in the database.
        """
        # Query recommended actions for this incident that match the resource/tool
        action = db.query(RecommendedAction).filter(
            RecommendedAction.incident_id == incident_id,
            RecommendedAction.action_type == tool_name,
            RecommendedAction.approval_status == "approved"
        ).first()
        
        if not action:
            logger.warning(f"Mutation {tool_name} for resource {resource_name} rejected: No explicit user approval found in DB.")
            return False
        
        logger.info(f"Mutation {tool_name} for resource {resource_name} approved via Action ID: {action.id}")
        return True
