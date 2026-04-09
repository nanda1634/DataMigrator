from sqlalchemy import Column, Integer, String, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    hashed_password = Column(String)

    # ✅ This MUST match the attribute name in UserRole
    roles = relationship("UserRole", back_populates="owner")

class UserRole(Base):
    __tablename__ = "user_roles"
    id = Column(Integer, primary_key=True, index=True)
    display_name = Column(String)
    app_type = Column(String)
    role_arn = Column(String, nullable=True)
    external_id = Column(String, nullable=True)
    db_host = Column(String, nullable=True)
    db_user = Column(String, nullable=True)
    db_pass = Column(String, nullable=True)
    db_name = Column(String, nullable=True)
    
    # ✅ ADD THESE MISSING COLUMNS:
    snowflake_account = Column(String, nullable=True)
    private_key_content = Column(String, nullable=True)
    private_key_passphrase = Column(String, nullable=True)
    
    user_id = Column(Integer, ForeignKey("users.id"))
    owner = relationship("User", back_populates="roles")