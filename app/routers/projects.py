from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import List
from ..database import get_db
from ..schemas import schemas
from ..models import models
from ..auth.auth import get_current_active_user, verify_manager
from datetime import datetime

router = APIRouter()

@router.get("/", response_model=List[schemas.Project])
async def get_projects(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    projects = db.query(models.Project).offset(skip).limit(limit).all()
    return projects

@router.post("/", response_model=schemas.Project)
async def create_project(
    project: schemas.ProjectCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    verify_manager(current_user)
    
    # Check if project name already exists
    db_project = db.query(models.Project).filter(models.Project.name == project.name).first()
    if db_project:
        raise HTTPException(status_code=400, detail="Project name already exists")
    
    # Create new project
    db_project = models.Project(**project.dict())
    db.add(db_project)
    db.commit()
    db.refresh(db_project)
    return db_project

@router.post("/{project_id}/allocations", response_model=schemas.ProjectAllocation)
async def allocate_user_to_project(
    project_id: int,
    allocation: schemas.ProjectAllocationCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    # Verify manager and project exists
    verify_manager(current_user)
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Verify manager is assigned to this project
    if project.manager_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to manage this project")
    
    # Check if user exists and is available
    user = db.query(models.User).filter(models.User.id == allocation.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.availability_status == models.AvailabilityStatus.UNAVAILABLE:
        raise HTTPException(status_code=400, detail="User is not available for allocation")
    
    # Check current project allocations for user
    current_allocations = db.query(models.ProjectAllocation).filter(
        models.ProjectAllocation.user_id == user.id,
        models.ProjectAllocation.end_date > datetime.utcnow()
    ).all()
    
    # Calculate total current allocation percentage
    total_allocation = sum(alloc.allocation_percentage for alloc in current_allocations)
    
    # Check if new allocation would exceed 100%
    if total_allocation + allocation.allocation_percentage > 100:
        raise HTTPException(
            status_code=400,
            detail=f"Total allocation would exceed 100%. Current total: {total_allocation}%"
        )
    
    # Check maximum number of projects (2)
    if len(current_allocations) >= 2:
        raise HTTPException(
            status_code=400,
            detail="User is already allocated to maximum number of projects (2)"
        )
    
    # Create allocation
    db_allocation = models.ProjectAllocation(**allocation.dict())
    db.add(db_allocation)
    
    # Update user availability status based on number of allocations
    if current_allocations == 0:
        user.availability_status = models.AvailabilityStatus.PARTIALLY_AVAILABLE
    elif current_allocations == 1:
        user.availability_status = models.AvailabilityStatus.UNAVAILABLE
    
    # Add audit log
    audit_log = models.AuditLog(
        user_id=user.id,
        action="project_allocation",
        details=f"Allocated to project {project.name} ({allocation.allocation_percentage}%)"
    )
    db.add(audit_log)
    
    db.commit()
    db.refresh(db_allocation)
    return db_allocation

@router.delete("/{project_id}/allocations/{allocation_id}")
async def remove_user_from_project(
    project_id: int,
    allocation_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_active_user)
):
    # Verify manager and project exists
    verify_manager(current_user)
    project = db.query(models.Project).filter(models.Project.id == project_id).first()
    if not project or project.manager_id != current_user.id:
        raise HTTPException(status_code=404, detail="Project not found or not authorized")
    
    # Find and delete allocation
    allocation = db.query(models.ProjectAllocation).filter(
        models.ProjectAllocation.id == allocation_id,
        models.ProjectAllocation.project_id == project_id
    ).first()
    
    if not allocation:
        raise HTTPException(status_code=404, detail="Allocation not found")
    
    # Update user availability status
    user = db.query(models.User).filter(models.User.id == allocation.user_id).first()
    remaining_allocations = db.query(models.ProjectAllocation).filter(
        models.ProjectAllocation.user_id == user.id,
        models.ProjectAllocation.end_date > datetime.utcnow(),
        models.ProjectAllocation.id != allocation_id
    ).count()
    
    if remaining_allocations == 1:
        user.availability_status = models.AvailabilityStatus.PARTIALLY_AVAILABLE
    elif remaining_allocations == 0:
        user.availability_status = models.AvailabilityStatus.AVAILABLE
    
    # Add audit log
    audit_log = models.AuditLog(
        user_id=user.id,
        action="project_deallocation",
        details=f"Removed from project {project.name}"
    )
    db.add(audit_log)
    
    db.delete(allocation)
    db.commit()
    
    return {"message": "Allocation removed successfully"}
