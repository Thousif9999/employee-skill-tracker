from pydantic import BaseModel, EmailStr
from typing import Optional, List
from datetime import datetime
from enum import Enum

class UserRole(str, Enum):
    EMPLOYEE = "employee"
    MANAGER = "manager"

class AvailabilityStatus(str, Enum):
    AVAILABLE = "available"
    PARTIALLY_AVAILABLE = "partially_available"
    UNAVAILABLE = "unavailable"

# User Schemas
class UserBase(BaseModel):
    email: EmailStr
    full_name: str
    role: UserRole

class UserCreate(UserBase):
    password: str

class ProjectAllocationResponse(BaseModel):
    id: int
    project_id: int
    start_date: datetime
    end_date: datetime
    allocation_percentage: int
    
    class Config:
        orm_mode = True

class User(UserBase):
    id: int
    is_active: bool
    availability_status: AvailabilityStatus
    created_at: datetime
    updated_at: datetime
    project_allocations: List[ProjectAllocationResponse] = []

    class Config:
        orm_mode = True

# Skill Schemas
class SkillBase(BaseModel):
    name: str
    description: Optional[str] = None

class SkillCreate(SkillBase):
    pass

class Skill(SkillBase):
    id: int
    created_at: datetime

    class Config:
        orm_mode = True

# UserSkill Schemas
class UserSkillBase(BaseModel):
    skill_id: int
    proficiency_level: int

class UserSkillCreate(UserSkillBase):
    pass

class UserSkill(UserSkillBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime
    skill: Skill

    class Config:
        orm_mode = True

# Project Schemas
class ProjectBase(BaseModel):
    name: str
    description: Optional[str] = None
    start_date: datetime
    end_date: datetime

class ProjectCreate(ProjectBase):
    manager_id: int

class Project(ProjectBase):
    id: int
    manager_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True

# ProjectAllocation Schemas
class ProjectAllocationBase(BaseModel):
    project_id: int
    user_id: int
    start_date: datetime
    end_date: datetime
    allocation_percentage: int

class ProjectAllocationCreate(ProjectAllocationBase):
    pass

class ProjectAllocation(ProjectAllocationBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        orm_mode = True

# Token Schemas
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
    role: Optional[UserRole] = None
