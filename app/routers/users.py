from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime
from ..database import get_db
from ..schemas import schemas
from ..models import models
from ..auth.auth import get_current_active_user, verify_manager
from sqlalchemy.orm import joinedload

router = APIRouter()

@router.get("/allocations", response_model=List[schemas.User])
async def get_users_with_allocations(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    verify_manager(current_user)  # Only managers can see all allocations
    
    # First, let's check and fix any inconsistent availability statuses
    users = db.query(models.User).all()
    for user in users:
        active_allocations = db.query(models.ProjectAllocation).filter(
            models.ProjectAllocation.user_id == user.id,
            models.ProjectAllocation.end_date > datetime.utcnow()
        ).count()
        
        # Get all active allocations for the user
        active_allocations = db.query(models.ProjectAllocation).filter(
            models.ProjectAllocation.user_id == user.id,
            models.ProjectAllocation.end_date > datetime.utcnow()
        ).all()
        
        # Calculate total allocation percentage
        total_allocation = sum(alloc.allocation_percentage for alloc in active_allocations)
        
        # Update status based on allocation percentage and count
        if total_allocation == 0:
            user.availability_status = models.AvailabilityStatus.AVAILABLE
        elif total_allocation >= 100 or len(active_allocations) >= 2:
            user.availability_status = models.AvailabilityStatus.UNAVAILABLE
        else:
            user.availability_status = models.AvailabilityStatus.PARTIALLY_AVAILABLE
    
    db.commit()
    
    # Now get the users with their allocations
    users = db.query(models.User)\
        .options(joinedload(models.User.project_allocations))\
        .options(joinedload(models.User.skills))\
        .offset(skip)\
        .limit(limit)\
        .all()
    return users

@router.get("/me", response_model=schemas.User)
async def read_users_me(current_user: models.User = Depends(get_current_active_user)):
    return current_user

@router.get("/", response_model=List[schemas.User])
async def get_users(
    skip: int = 0,
    limit: int = 100,
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    verify_manager(current_user)
    users = db.query(models.User).offset(skip).limit(limit).all()
    return users

@router.put("/me/status", response_model=schemas.User)
async def update_user_status(
    status: models.AvailabilityStatus,
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    current_user.availability_status = status
    db.commit()
    db.refresh(current_user)
    
    # Log the status change
    audit_log = models.AuditLog(
        user_id=current_user.id,
        action="status_change",
        details=f"Status changed to {status}"
    )
    db.add(audit_log)
    db.commit()
    
    return current_user

@router.get("/me/skills", response_model=List[schemas.UserSkill])
async def get_user_skills(
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    return current_user.skills

@router.post("/me/skills", response_model=schemas.UserSkill)
async def add_user_skill(
    skill: schemas.UserSkillCreate,
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    # Check if skill exists
    db_skill = db.query(models.Skill).filter(models.Skill.id == skill.skill_id).first()
    if not db_skill:
        raise HTTPException(status_code=404, detail="Skill not found")
    
    # Check if user already has this skill
    existing_skill = db.query(models.UserSkill).filter(
        models.UserSkill.user_id == current_user.id,
        models.UserSkill.skill_id == skill.skill_id
    ).first()
    
    if existing_skill:
        raise HTTPException(status_code=400, detail="Skill already added for this user")
    
    db_user_skill = models.UserSkill(
        user_id=current_user.id,
        skill_id=skill.skill_id,
        proficiency_level=skill.proficiency_level
    )
    
    db.add(db_user_skill)
    
    # Add audit log
    audit_log = models.AuditLog(
        user_id=current_user.id,
        action="skill_add",
        details=f"Added skill {db_skill.name} with proficiency {skill.proficiency_level}"
    )
    db.add(audit_log)
    
    db.commit()
    db.refresh(db_user_skill)
    return db_user_skill

@router.put("/me/skills/{skill_id}", response_model=schemas.UserSkill)
async def update_user_skill(
    skill_id: int,
    skill_update: schemas.UserSkillCreate,
    current_user: models.User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    db_user_skill = db.query(models.UserSkill).filter(
        models.UserSkill.user_id == current_user.id,
        models.UserSkill.skill_id == skill_id
    ).first()
    
    if not db_user_skill:
        raise HTTPException(status_code=404, detail="Skill not found for this user")
    
    old_level = db_user_skill.proficiency_level
    db_user_skill.proficiency_level = skill_update.proficiency_level
    
    # Add audit log
    audit_log = models.AuditLog(
        user_id=current_user.id,
        action="skill_update",
        details=f"Updated skill proficiency from {old_level} to {skill_update.proficiency_level}"
    )
    db.add(audit_log)
    
    db.commit()
    db.refresh(db_user_skill)
    return db_user_skill
