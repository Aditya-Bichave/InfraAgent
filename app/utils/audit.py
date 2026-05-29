import json
import logging
from sqlalchemy.orm import Session
from app.db.models import AuditLog

logger = logging.getLogger("infraagent.audit")

def log_tool_call(
    db: Session,
    incident_id: str,
    agent_name: str,
    tool_name: str,
    input_args: dict | str,
    output: dict | str,
    risk_level: str,
    status: str
) -> AuditLog | None:
    try:
        # Convert input/output to strings
        input_str = input_args if isinstance(input_args, str) else json.dumps(input_args)
        output_str = output if isinstance(output, str) else json.dumps(output)
        
        # Limit output length in database if too large
        if len(output_str) > 10000:
            output_str = output_str[:10000] + "... [TRUNCATED]"
            
        audit_entry = AuditLog(
            incident_id=incident_id,
            agent_name=agent_name,
            tool_name=tool_name,
            input=input_str,
            output=output_str,
            risk_level=risk_level,
            status=status
        )
        
        db.add(audit_entry)
        db.commit()
        db.refresh(audit_entry)
        logger.info(f"Audit Log created: {agent_name} executed {tool_name} with status {status}")
        return audit_entry
    except Exception as e:
        logger.error(f"Failed to write audit log to database: {e}")
        db.rollback()
        return None
