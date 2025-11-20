# filename: draft_manager.py
from typing import Dict, Optional, List
from datetime import datetime, timedelta
import schemas

class DraftManager:
    """In-memory draft storage with expiration"""
    
    def __init__(self):
        self._drafts: Dict[str, schemas.ScheduleDraft] = {}
        self._draft_expiry = timedelta(hours=24)  # 24-hour expiry
    
    def _get_draft_key(self, section_id: int, academic_year_id: int) -> str:
        return f"{section_id}_{academic_year_id}"
    
    def save_draft(self, draft: schemas.ScheduleDraft) -> bool:
        """Save a schedule draft"""
        try:
            draft_key = self._get_draft_key(draft.section_id, draft.academic_year_id)
            draft.last_modified = datetime.now()
            self._drafts[draft_key] = draft
            return True
        except Exception as e:
            print(f"Error saving draft: {e}")
            return False
    
    def get_draft(self, section_id: int, academic_year_id: int) -> Optional[schemas.ScheduleDraft]:
        """Retrieve a schedule draft"""
        draft_key = self._get_draft_key(section_id, academic_year_id)
        draft = self._drafts.get(draft_key)
        
        # Check expiry
        if draft and datetime.now() - draft.last_modified > self._draft_expiry:
            self._drafts.pop(draft_key, None)
            return None
            
        return draft
    
    def delete_draft(self, section_id: int, academic_year_id: int) -> bool:
        """Delete a schedule draft"""
        draft_key = self._get_draft_key(section_id, academic_year_id)
        if draft_key in self._drafts:
            del self._drafts[draft_key]
            return True
        return False
    
    def cleanup_expired_drafts(self):
        """Clean up expired drafts - call periodically"""
        now = datetime.now()
        expired_keys = [
            key for key, draft in self._drafts.items()
            if now - draft.last_modified > self._draft_expiry
        ]
        for key in expired_keys:
            del self._drafts[key]
        print(f"Cleaned up {len(expired_keys)} expired drafts")

# Global instance
draft_manager = DraftManager()