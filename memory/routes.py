from . import get_agent_memory, get_memory_manager

"""Let users see and delete what the assistant remembers about them (transparency + right to erasure)."""
from fastapi import APIRouter, Depends, HTTPException


from backend.auth import get_current_user  # <-- adapt to your JWT dependency

router = APIRouter(prefix="/memory", tags=["memory"])


def _uid(user) -> str:
    return str(user["id"] if isinstance(user, dict) else user.id)


@router.get("")
def list_memories(user=Depends(get_current_user)):
    mems = get_memory_manager().store.list_active(_uid(user))
    return [{k: m[k] for k in ("id", "type", "key", "content", "tags", "created_at")} for m in mems]


@router.delete("/{memory_id}")
def delete_memory(memory_id: str, user=Depends(get_current_user)):
    if not get_memory_manager().store.soft_delete(_uid(user), memory_id):
        raise HTTPException(404, "Memory not found")
    return {"deleted": memory_id}


@router.delete("")
def forget_everything(user=Depends(get_current_user)):
    return {"deleted": get_agent_memory().forget_user(_uid(user))}   # profile/episodic memories, summaries, tool logs
