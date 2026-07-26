import os
import re
import json
import logging
import httpx
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.future import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import User, Officer, FIRRecord
from app.auth import get_current_user

logger = logging.getLogger("chatbot_router")

router = APIRouter(prefix="/chatbot", tags=["AI Command Chatbot"])

class ChatQuery(BaseModel):
    query: str

# --- Rule-Based Regex Intent Parser (Offline Fallback) ---
def local_regex_intent_parser(query: str) -> Dict[str, Any]:
    print("[MOCK CHATBOT] Running local regex intent extractor...")
    
    # 1. Badge search (4-6 digits)
    badge_match = re.search(r'\b\d{4,6}\b', query)
    badge_no = badge_match.group(0) if badge_match else None
    
    # 2. Name search (Extract capitalized words or common seeded names)
    seeded_names = ["Ramesh", "Umesh", "Suresh", "Satish", "Prakash", "Shiva", "Basavaraj", "Anand", "Deepak", "Mallikarjun"]
    officer_name = None
    for name in seeded_names:
        if name.lower() in query.lower():
            officer_name = name
            break
            
    # If not in seeded names, check for "Officer X" or "Inspector Y"
    if not officer_name:
        name_match = re.search(r'(?:officer|inspector|officer badge|constable)\s+([A-Za-z]+)', query, re.IGNORECASE)
        if name_match:
            officer_name = name_match.group(1).strip()

    # 3. Request type
    request_type = "both"
    if any(k in query.lower() for k in ["active", "working", "investigating", "current", "pending"]):
        request_type = "active"
    elif any(k in query.lower() for k in ["solved", "closed", "resolved", "completed"]):
        request_type = "solved"
        
    return {
        "officer_name": officer_name,
        "badge_no": badge_no,
        "request_type": request_type
    }

# --- Anthropic Claude API Parser ---
async def call_claude_intent_extractor(query: str) -> Dict[str, Any]:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        return local_regex_intent_parser(query)
        
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json"
    }
    
    system_prompt = (
        "You are a structured intent extractor for the Karnataka State Police Crime Analytical platform. "
        "Your task is to parse the user's question and extract the target officer name (officer_name), "
        "their badge number (badge_no), and whether the user is asking for active cases ('active'), "
        "solved case history ('solved'), or both ('both'). "
        "You must output STRICTLY a JSON object with keys: 'officer_name', 'badge_no', 'request_type'. "
        "If a key is not mentioned, return null. Do NOT add markdown blocks or explanations."
    )
    
    body = {
        "model": "claude-sonnet-4-6",
        "max_tokens": 1000,
        "system": system_prompt,
        "messages": [{"role": "user", "content": query}]
    }
    
    try:
        async with httpx.AsyncClient() as client:
            res = await client.post(url, headers=headers, json=body, timeout=10.0)
            if res.status_code == 200:
                content = res.json()["content"][0]["text"].strip()
                # Clean markdown wrapper if Claude returns it
                if content.startswith("```json"):
                    content = content[7:-3].strip()
                elif content.startswith("```"):
                    content = content[3:-3].strip()
                    
                parsed = json.loads(content)
                return {
                    "officer_name": parsed.get("officer_name"),
                    "badge_no": parsed.get("badge_no"),
                    "request_type": parsed.get("request_type", "both")
                }
            else:
                logger.warning(f"Claude API failed with status {res.status_code}. Using local fallback.")
                return local_regex_intent_parser(query)
    except Exception as e:
        logger.error(f"Claude request exception: {e}. Using local fallback.")
        return local_regex_intent_parser(query)

# --- POST Query Router ---

@router.post("/query")
async def chatbot_query(
    request: ChatQuery,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Parses natural language query for officer names/badges and pulls real matching database records.
    Explicitly does NOT invent case files.
    """
    query = request.query
    if not query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
        
    # Extract structured intent using Claude (or regex fallback)
    intent = await call_claude_intent_extractor(query)
    
    officer_name = intent.get("officer_name")
    badge_no = intent.get("badge_no")
    request_type = intent.get("request_type", "both")
    
    # Query database for officer match
    officer = None
    if badge_no:
        off_res = await db.execute(select(Officer).filter(Officer.badge_no == str(badge_no)))
        officer = off_res.scalars().first()
        
    if not officer and officer_name:
        # Fuzzy matching name
        off_res = await db.execute(select(Officer).filter(Officer.name.like(f"%{officer_name}%")))
        officer = off_res.scalars().first()
        
    # Handle Scoping Check
    if officer and current_user.role in ["DISTRICT_OFFICER", "INVESTIGATOR"] and officer.district != current_user.district:
        return {
            "summary": "Officer matching query found, but they are outside your jurisdictional boundary scope (RLS Restriction). Access is blocked.",
            "officer_name": officer.name,
            "badge_no": officer.badge_no,
            "cases": []
        }
        
    if not officer:
        return {
            "summary": "No officer matching that name or badge number was found in the active personnel registry. Please try searching with a badge number like '4021' or '4022'.",
            "officer_name": None,
            "badge_no": None,
            "cases": []
        }
        
    # Retrieve their case files
    cases_res = await db.execute(select(FIRRecord).filter(FIRRecord.investigating_officer_id == officer.id))
    all_cases = cases_res.scalars().all()
    
    solved_statuses = ["Solved", "Chargesheet Filed", "Closed"]
    
    # Filter cases by intent
    filtered_cases = []
    if request_type == "active":
        filtered_cases = [c for c in all_cases if c.status not in solved_statuses]
    elif request_type == "solved":
        filtered_cases = [c for c in all_cases if c.status in solved_statuses]
    else:
        filtered_cases = all_cases
        
    active_count = len([c for c in all_cases if c.status not in solved_statuses])
    solved_count = len([c for c in all_cases if c.status in solved_statuses])
    
    # Build Natural Language Summary using database facts
    summary = (
        f"Verified Officer: **{officer.name}** (Badge: **{officer.badge_no}**), ranking as **{officer.rank}** "
        f"at **{officer.station}** ({officer.district} district). "
        f"They are currently investigating **{active_count} active cases** and have resolved **{solved_count} cases** historically."
    )
    
    if request_type == "active":
        summary += f" Showing their {len(filtered_cases)} currently active case files."
    elif request_type == "solved":
        summary += f" Showing their {len(filtered_cases)} resolved/closed case files."
    else:
        summary += f" Showing all {len(filtered_cases)} assigned caseload entries."
        
    # Format case list
    cases_payload = [
        {
            "id": c.id,
            "fir_no": c.fir_no,
            "crime_type": c.crime_type,
            "status": c.status,
            "station": c.station,
            "date_reported": c.date_reported.strftime("%Y-%m-%d")
        }
        for c in filtered_cases
    ]
    
    return {
        "summary": summary,
        "officer_name": officer.name,
        "badge_no": officer.badge_no,
        "cases": cases_payload
    }
