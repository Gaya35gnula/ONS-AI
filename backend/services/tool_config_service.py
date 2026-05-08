"""
Tool Configuration Service
Centralized service for managing tool configurations, defaults, and workflows
"""
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import and_

from backend.models.tool_config import (
    ToolConfiguration,
    ToolDefaults,
    ToolUsagePattern,
    CrossToolWorkflow
)
from backend.schemas.tool_config import (
    ToolConfigurationCreate,
    ToolDefaultsCreate,
    ToolDefaultsUpdate,
    ToolUsagePatternCreate,
    CrossToolWorkflowCreate,
    CrossToolWorkflowUpdate
)


class ToolConfigService:
    """Service for managing tool configurations"""
    
    # Cache duration for different config types (in hours)
    CACHE_DURATIONS = {
        "projects": 24,  # Jira projects change infrequently
        "channels": 12,  # Slack channels can be created more often
        "databases": 24,  # Notion databases
        "pipelines": 24,  # HubSpot pipelines
        "users": 6,  # User lists change more often
        "fields": 48,  # Field schemas rarely change
    }
    
    @staticmethod
    def get_configuration(
        db: Session,
        connector_id: int,
        config_type: str,
        force_refresh: bool = False
    ) -> Optional[ToolConfiguration]:
        """
        Get cached configuration for a connector
        Returns None if not cached or expired (unless force_refresh)
        """
        query = db.query(ToolConfiguration).filter(
            and_(
                ToolConfiguration.connector_id == connector_id,
                ToolConfiguration.config_type == config_type
            )
        )
        
        config = query.first()
        
        if not config:
            return None
        
        # Check if expired
        if config.expires_at and config.expires_at < datetime.utcnow():
            if not force_refresh:
                return None
        
        return config
    
    @staticmethod
    def save_configuration(
        db: Session,
        workspace_id: UUID,
        connector_id: int,
        connector_type: str,
        config_type: str,
        config_data: Dict[str, Any]
    ) -> ToolConfiguration:
        """
        Save or update tool configuration with automatic cache expiry
        """
        # Calculate expiry time
        cache_hours = ToolConfigService.CACHE_DURATIONS.get(config_type, 24)
        expires_at = datetime.utcnow() + timedelta(hours=cache_hours)
        
        # Check if exists
        existing = db.query(ToolConfiguration).filter(
            and_(
                ToolConfiguration.connector_id == connector_id,
                ToolConfiguration.config_type == config_type
            )
        ).first()
        
        if existing:
            # Update existing
            existing.config_data = config_data
            existing.fetched_at = datetime.utcnow()
            existing.expires_at = expires_at
            existing.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(existing)
            return existing
        
        # Create new
        config = ToolConfiguration(
            workspace_id=workspace_id,
            connector_id=connector_id,
            connector_type=connector_type,
            config_type=config_type,
            config_data=config_data,
            expires_at=expires_at
        )
        db.add(config)
        db.commit()
        db.refresh(config)
        return config
    
    @staticmethod
    def get_all_configurations(
        db: Session,
        connector_id: int
    ) -> List[ToolConfiguration]:
        """Get all configurations for a connector"""
        return db.query(ToolConfiguration).filter(
            ToolConfiguration.connector_id == connector_id
        ).all()
    
    @staticmethod
    def get_defaults(
        db: Session,
        connector_id: int
    ) -> Optional[ToolDefaults]:
        """Get default settings for a connector"""
        return db.query(ToolDefaults).filter(
            ToolDefaults.connector_id == connector_id
        ).first()
    
    @staticmethod
    def save_defaults(
        db: Session,
        workspace_id: UUID,
        connector_id: int,
        connector_type: str,
        defaults: Dict[str, Any],
        field_mappings: Optional[Dict[str, Any]] = None,
        auto_actions: Optional[List[Dict[str, Any]]] = None
    ) -> ToolDefaults:
        """Save or update default settings for a connector"""
        existing = db.query(ToolDefaults).filter(
            ToolDefaults.connector_id == connector_id
        ).first()
        
        if existing:
            # Update existing
            existing.defaults = defaults
            if field_mappings is not None:
                existing.field_mappings = field_mappings
            if auto_actions is not None:
                existing.auto_actions = auto_actions
            existing.updated_at = datetime.utcnow()
            db.commit()
            db.refresh(existing)
            return existing
        
        # Create new
        defaults_obj = ToolDefaults(
            workspace_id=workspace_id,
            connector_id=connector_id,
            connector_type=connector_type,
            defaults=defaults,
            field_mappings=field_mappings,
            auto_actions=auto_actions
        )
        db.add(defaults_obj)
        db.commit()
        db.refresh(defaults_obj)
        return defaults_obj
    
    @staticmethod
    def update_defaults(
        db: Session,
        connector_id: int,
        update_data: ToolDefaultsUpdate
    ) -> Optional[ToolDefaults]:
        """Update specific fields in defaults"""
        defaults = db.query(ToolDefaults).filter(
            ToolDefaults.connector_id == connector_id
        ).first()
        
        if not defaults:
            return None
        
        if update_data.defaults is not None:
            defaults.defaults = {**defaults.defaults, **update_data.defaults}
        if update_data.field_mappings is not None:
            defaults.field_mappings = update_data.field_mappings
        if update_data.auto_actions is not None:
            defaults.auto_actions = update_data.auto_actions
        
        defaults.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(defaults)
        return defaults
    
    @staticmethod
    def track_usage(
        db: Session,
        workspace_id: UUID,
        connector_type: str,
        action_type: str,
        used_config: Dict[str, Any],
        employee_id: Optional[UUID] = None,
        context_data: Optional[Dict[str, Any]] = None,
        success: bool = True,
        user_feedback: Optional[int] = None
    ) -> ToolUsagePattern:
        """Track tool usage pattern for learning"""
        pattern = ToolUsagePattern(
            workspace_id=workspace_id,
            employee_id=employee_id,
            connector_type=connector_type,
            action_type=action_type,
            context_data=context_data,
            used_config=used_config,
            success=success,
            user_feedback=user_feedback
        )
        db.add(pattern)
        db.commit()
        db.refresh(pattern)
        return pattern
    
    @staticmethod
    def get_usage_patterns(
        db: Session,
        workspace_id: UUID,
        connector_type: str,
        action_type: str,
        limit: int = 10
    ) -> List[ToolUsagePattern]:
        """Get recent successful usage patterns for learning"""
        return db.query(ToolUsagePattern).filter(
            and_(
                ToolUsagePattern.workspace_id == workspace_id,
                ToolUsagePattern.connector_type == connector_type,
                ToolUsagePattern.action_type == action_type,
                ToolUsagePattern.success == True
            )
        ).order_by(ToolUsagePattern.created_at.desc()).limit(limit).all()
    
    @staticmethod
    def get_smart_defaults(
        db: Session,
        workspace_id: UUID,
        connector_id: int,
        action_type: str
    ) -> Dict[str, Any]:
        """
        Get smart defaults by combining:
        1. User-configured defaults
        2. Learned patterns from past usage
        """
        result = {}
        
        # Get user-configured defaults
        defaults = ToolConfigService.get_defaults(db, connector_id)
        if defaults and defaults.defaults:
            result.update(defaults.defaults)
        
        # Get learned patterns
        from backend.models.tool_connection import ToolConnection
        connection = db.query(ToolConnection).filter(ToolConnection.id == connector_id).first()
        if not connection:
            return result
        connector_type = getattr(connection, "connector_type", None) or ""
        patterns = ToolConfigService.get_usage_patterns(
            db,
            workspace_id,
            connector_type,
            action_type,
            limit=5
        )
        
        # Analyze patterns to find most common configs
        if patterns:
            config_counts = {}
            for pattern in patterns:
                for key, value in pattern.used_config.items():
                    if key not in config_counts:
                        config_counts[key] = {}
                    
                    value_str = str(value)
                    if value_str not in config_counts[key]:
                        config_counts[key][value_str] = 0
                    config_counts[key][value_str] += 1
            
            # Add most common values as learned defaults (if not already set)
            for key, value_counts in config_counts.items():
                if key not in result:
                    most_common = max(value_counts.items(), key=lambda x: x[1])
                    result[f"learned_{key}"] = most_common[0]
        
        return result
    
    @staticmethod
    def create_workflow(
        db: Session,
        workspace_id: UUID,
        name: str,
        trigger_tool: str,
        trigger_event: str,
        steps: List[Dict[str, Any]],
        description: Optional[str] = None,
        enabled: bool = True
    ) -> CrossToolWorkflow:
        """Create a cross-tool workflow"""
        workflow = CrossToolWorkflow(
            workspace_id=workspace_id,
            name=name,
            description=description,
            trigger_tool=trigger_tool,
            trigger_event=trigger_event,
            steps=steps,
            enabled=enabled
        )
        db.add(workflow)
        db.commit()
        db.refresh(workflow)
        return workflow
    
    @staticmethod
    def get_workflows_for_trigger(
        db: Session,
        workspace_id: UUID,
        trigger_tool: str,
        trigger_event: str
    ) -> List[CrossToolWorkflow]:
        """Get enabled workflows for a specific trigger"""
        return db.query(CrossToolWorkflow).filter(
            and_(
                CrossToolWorkflow.workspace_id == workspace_id,
                CrossToolWorkflow.trigger_tool == trigger_tool,
                CrossToolWorkflow.trigger_event == trigger_event,
                CrossToolWorkflow.enabled == True
            )
        ).all()
