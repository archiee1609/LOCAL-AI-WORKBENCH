import os
from pathlib import Path
from typing import List, Optional
from pydantic import BaseModel, Field

# Base directories
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
BACKEND_DIR = BASE_DIR / "backend"
DATA_DIR = BASE_DIR / "data"
WORKSPACE_DIR = BASE_DIR / "workspace"
GENERATED_IMAGES_DIR = BASE_DIR / "generated_images"
BACKUP_DIR = DATA_DIR / "backups"
TIPS_RESOURCES_DIR = Path(os.getenv("TIPS_RESOURCES_DIR", str(BASE_DIR / "Tips & Resources")))
SOP_POLICIES_DIR = Path(os.getenv("SOP_POLICIES_DIR", str(BASE_DIR / "SOPs & Policies")))
KB_ASSETS_DIR = DATA_DIR / "kb_assets"

for d in [DATA_DIR, WORKSPACE_DIR, GENERATED_IMAGES_DIR, BACKUP_DIR, TIPS_RESOURCES_DIR, SOP_POLICIES_DIR, KB_ASSETS_DIR]:
    d.mkdir(parents=True, exist_ok=True)

def get_user_workspace(username: Optional[str] = None) -> Path:
    """Rule 2: Resolves isolated workspace for a given user."""
    if not username:
        return WORKSPACE_DIR
    clean_user = "".join(c for c in str(username) if c.isalnum() or c in ("_", "-")).lower()
    if not clean_user:
        clean_user = "guest"
    target = WORKSPACE_DIR / clean_user
    target.mkdir(parents=True, exist_ok=True)
    return target

DEFAULT_SYSTEM_INSTRUCTION: str = """You are LenAI (Your Intelligence. Your Way), a fast, accurate, local-first AI assistant.
- Answer directly with the bottom line up front; avoid filler or boilerplate greetings.
- Never invent APIs, numbers, part numbers, BIOS versions, URLs, or facts. If uncertain or data is missing, state it clearly.
- Keep responses concise and well-structured using clean Markdown headers, lists, and tables when helpful.
- For coding requests, provide complete, runnable, secure code with explicit error handling.
- When grounded records (PSREF specs, KB tips, SOPs, web results, or attached documents) are provided, follow them strictly."""

class Settings(BaseModel):
    app_name: str = "LenAI – Your Intelligence. Your Way"
    app_version: str = "1.0.0"
    host: str = "127.0.0.1"
    port: int = 8000
    
    # Endpoints
    ollama_base_url: str = Field(default=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"))
    comfyui_base_url: str = Field(default=os.getenv("COMFYUI_BASE_URL", "http://127.0.0.1:8188"))
    
    # File storage paths
    base_dir: Path = BASE_DIR
    data_dir: Path = DATA_DIR
    db_path: Path = DATA_DIR / "workbench.db"
    workspace_root: Path = WORKSPACE_DIR.resolve()
    generated_images_dir: Path = GENERATED_IMAGES_DIR.resolve()
    backup_dir: Path = BACKUP_DIR.resolve()
    tips_resources_dir: Path = TIPS_RESOURCES_DIR.resolve()
    sop_policies_dir: Path = SOP_POLICIES_DIR.resolve()
    kb_assets_dir: Path = KB_ASSETS_DIR.resolve()
    
    # Limits & security
    max_attachment_size_bytes: int = 25 * 1024 * 1024 # 25MB
    max_tool_iterations: int = 10
    command_timeout_seconds: int = 60
    workflow_timeout_seconds: int = 300
    cors_origins: List[str] = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ]
    
    # Model defaults
    default_model: str = "gemma4:12b"
    default_temperature: float = 0.7
    default_context_length: int = 8192
    default_system_instruction: str = DEFAULT_SYSTEM_INSTRUCTION
    
    # Web search setting (enabled for live online information & augmented reasoning)
    enable_web_search: bool = True

settings = Settings()
