import hashlib
import json
import os
from datetime import datetime
from pathlib import Path

class SessionStore:
    def __init__(self,project_dir : str | None = None,session_id : str | None = None):
        self.project_dir = os.path.abspath(project_dir or os.getcwd())

        # Use MYAGENT_History_DIR from .env if set , otherwise fall back to user home 
        custom_root = os.getenv("MYAGENT_HISTORY_DIR")
        root_dir = (
            Path(custom_root) if custom_root else Path.home() / ".myagent" / "projects"
        )

        self.base_dir = root_dir / self._project_key()
        self.base_dir.mkdir(parents = True,exist_ok=True)

        self.session_id = session_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.file_path = self.base_dir / f"{self.session_id}.jsonl"
    
    def _project_key(self)->str:
        folder_name = Path(self.project_dir).name
        short_hash = hashlib.sha256(self.project_dir.encode()).hexdigest()[:8]
        return f"{short_hash}_{folder_name}"
    
    def append(self,message:dict):
        with open(self.file_path,'a',encoding="utf-8") as f:
            f.write(json.dumps(message,ensure_ascii=False)+'\n')
    def rewrite(self,messages:dict):
        with open(self.file_path,"w",encoding="utf-8") as f:
            f.write(json.dumps(messages,ensure_ascii=False)+'\n')
    
        
    def load(self)->list[dict]:
        if not self.file_path.exists():
            return []
        with open(self.file_path,"r",encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]
    
    @classmethod
    def resume_latest(cls,project_dir : str | None = None)->"SessionStore":
        temp = cls(project_dir=project_dir)
        files = sorted(temp.base_dir.glob("*.jsonl"))
        if not files:
            return temp
        return cls(project_dir=project_dir,session_id=files[-1].stem)

