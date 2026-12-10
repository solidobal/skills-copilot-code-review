"""
Endpoints for announcements management
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Dict, Any, Optional, List
from datetime import datetime
from bson import ObjectId

from ..database import announcements_collection, teachers_collection

router = APIRouter(
    prefix="/announcements",
    tags=["announcements"]
)


@router.get("", response_model=List[Dict[str, Any]])
@router.get("/", response_model=List[Dict[str, Any]])
def get_announcements() -> List[Dict[str, Any]]:
    """
    Get all active announcements (considering start_date and expiration_date)
    """
    today = datetime.now().strftime("%Y-%m-%d")

    announcements = []
    for announcement in announcements_collection.find():
        # Convert ObjectId to string for JSON serialization
        announcement["_id"] = str(announcement["_id"])

        # Check if announcement is active based on dates
        start_date = announcement.get("start_date", "")
        expiration_date = announcement.get("expiration_date", "")

        if start_date and start_date > today:
            continue  # Announcement hasn't started yet
        if expiration_date and expiration_date < today:
            continue  # Announcement has expired

        announcements.append(announcement)

    return announcements


@router.get("/all", response_model=List[Dict[str, Any]])
def get_all_announcements(teacher_username: Optional[str] = Query(None)) -> List[Dict[str, Any]]:
    """
    Get all announcements (including expired/future) - requires teacher authentication
    """
    # Check teacher authentication
    if not teacher_username:
        raise HTTPException(
            status_code=401, detail="Authentication required for this action")

    teacher = teachers_collection.find_one({"_id": teacher_username})
    if not teacher:
        raise HTTPException(
            status_code=401, detail="Invalid teacher credentials")

    announcements = []
    for announcement in announcements_collection.find():
        announcement["_id"] = str(announcement["_id"])
        announcements.append(announcement)

    return announcements


@router.post("", response_model=Dict[str, Any])
def create_announcement(
    title: str,
    message: str,
    expiration_date: str,
    start_date: Optional[str] = None,
    teacher_username: Optional[str] = Query(None)
) -> Dict[str, Any]:
    """
    Create a new announcement - requires teacher authentication
    Required fields: title, message, expiration_date
    Optional fields: start_date
    """
    # Check teacher authentication
    if not teacher_username:
        raise HTTPException(
            status_code=401, detail="Authentication required for this action")

    teacher = teachers_collection.find_one({"_id": teacher_username})
    if not teacher:
        raise HTTPException(
            status_code=401, detail="Invalid teacher credentials")

    # Validate dates
    today = datetime.now().strftime("%Y-%m-%d")
    if expiration_date < today:
        raise HTTPException(
            status_code=400, detail="Expiration date must be in the future")

    if start_date and start_date < today:
        raise HTTPException(
            status_code=400, detail="Start date must be today or in the future")

    # Create announcement
    announcement = {
        "title": title,
        "message": message,
        "start_date": start_date if start_date else today,
        "expiration_date": expiration_date,
        "created_by": teacher_username,
        "created_at": datetime.now().isoformat() + "Z"
    }

    result = announcements_collection.insert_one(announcement)

    announcement["_id"] = str(result.inserted_id)
    return announcement


@router.put("/{announcement_id}", response_model=Dict[str, Any])
def update_announcement(
    announcement_id: str,
    title: Optional[str] = None,
    message: Optional[str] = None,
    start_date: Optional[str] = None,
    expiration_date: Optional[str] = None,
    teacher_username: Optional[str] = Query(None)
) -> Dict[str, Any]:
    """
    Update an announcement - requires teacher authentication
    """
    # Check teacher authentication
    if not teacher_username:
        raise HTTPException(
            status_code=401, detail="Authentication required for this action")

    teacher = teachers_collection.find_one({"_id": teacher_username})
    if not teacher:
        raise HTTPException(
            status_code=401, detail="Invalid teacher credentials")

    # Build update dictionary with only provided fields
    update_data = {}
    if title is not None:
        update_data["title"] = title
    if message is not None:
        update_data["message"] = message
    if start_date is not None:
        update_data["start_date"] = start_date
    if expiration_date is not None:
        update_data["expiration_date"] = expiration_date

    if not update_data:
        raise HTTPException(
            status_code=400, detail="No fields to update")

    # Validate dates if provided
    today = datetime.now().strftime("%Y-%m-%d")
    if expiration_date and expiration_date < today:
        raise HTTPException(
            status_code=400, detail="Expiration date must be in the future")

    if start_date and start_date < today:
        raise HTTPException(
            status_code=400, detail="Start date must be today or in the future")

    # Update announcement
    try:
        result = announcements_collection.update_one(
            {"_id": ObjectId(announcement_id)},
            {"$set": update_data}
        )

        if result.matched_count == 0:
            raise HTTPException(
                status_code=404, detail="Announcement not found")

        # Return updated announcement
        announcement = announcements_collection.find_one(
            {"_id": ObjectId(announcement_id)})
        announcement["_id"] = str(announcement["_id"])
        return announcement
    except Exception as e:
        if "Announcement not found" in str(e):
            raise
        raise HTTPException(
            status_code=400, detail="Invalid announcement ID")


@router.delete("/{announcement_id}")
def delete_announcement(
    announcement_id: str,
    teacher_username: Optional[str] = Query(None)
) -> Dict[str, Any]:
    """
    Delete an announcement - requires teacher authentication
    """
    # Check teacher authentication
    if not teacher_username:
        raise HTTPException(
            status_code=401, detail="Authentication required for this action")

    teacher = teachers_collection.find_one({"_id": teacher_username})
    if not teacher:
        raise HTTPException(
            status_code=401, detail="Invalid teacher credentials")

    # Delete announcement
    try:
        result = announcements_collection.delete_one(
            {"_id": ObjectId(announcement_id)})

        if result.deleted_count == 0:
            raise HTTPException(
                status_code=404, detail="Announcement not found")

        return {"message": "Announcement deleted successfully"}
    except Exception as e:
        if "Announcement not found" in str(e):
            raise
        raise HTTPException(
            status_code=400, detail="Invalid announcement ID")
