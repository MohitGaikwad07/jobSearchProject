import logging
import re
from datetime import datetime, timezone
from typing import Any

from app.agents.prompts import RESUME_SELECTION_SYSTEM_PROMPT
from app.agents.state import JobPilotState
from app.schemas.schemas import ResumeSelectionSchema
from app.services.llm_service import llm_service
from app.services.pdf_service import AI_SKILL_SET, SW_SKILL_SET

logger = logging.getLogger(__name__)

AI_ROLE_KEYWORDS = [
    "ai engineer", "artificial intelligence", "machine learning", "ml engineer",
    "generative ai", "genai", "llm", "rag", "nlp", "data scientist", "data science",
    "ai agent", "deep learning", "applied ai", "computer vision", "prompt engineer",
    "langchain", "langgraph", "mlops",
]

SW_ROLE_KEYWORDS = [
    "software developer", "software engineer", "java developer", "python developer",
    "backend developer", "backend engineer", "frontend developer", "frontend engineer",
    "full stack", "fullstack", "web developer", "application developer",
    "django developer", "react developer", "sde", "swe", "node.js", "spring boot",
]


def _score_resume_against_job(resume: dict[str, Any] | None, extracted_job: dict[str, Any], resume_kind: str) -> tuple[float, list[str], list[str]]:
    if not resume:
        return 0.0, [], []

    title = (extracted_job.get("job_title") or "").lower()
    desc = (extracted_job.get("job_description") or "").lower()
    req_skills = [s.lower() for s in (extracted_job.get("required_skills") or [])]
    pref_skills = [s.lower() for s in (extracted_job.get("preferred_skills") or [])]
    combined_job = f"{title} {desc} {' '.join(req_skills)} {' '.join(pref_skills)}"

    meta = resume.get("parsed_metadata") or {}
    resume_skills = [s for s in (meta.get("skills") or [])]
    resume_skills_lower = {s.lower() for s in resume_skills}
    resume_text_lower = (resume.get("extracted_text") or "").lower()

    # 1. Required + preferred skill overlap (up to 55 pts)
    matched_skills = []
    req_hits = 0
    for sk in req_skills:
        if sk in resume_skills_lower or re.search(r"(?<![A-Za-z0-9])" + re.escape(sk) + r"(?![A-Za-z0-9])", resume_text_lower):
            req_hits += 1
            matched_skills.append(sk.title() if len(sk) > 3 else sk.upper())

    pref_hits = 0
    for sk in pref_skills:
        if sk in resume_skills_lower or sk in resume_text_lower:
            pref_hits += 1
            if sk.title() not in matched_skills:
                matched_skills.append(sk.title() if len(sk) > 3 else sk.upper())

    if req_skills:
        skill_score = (req_hits / max(len(req_skills), 1)) * 45 + min(10.0, pref_hits * 2.5)
    else:
        # Fallback: direct skill hits in JD text
        direct_hits = [s for s in resume_skills if s.lower() in combined_job]
        matched_skills = direct_hits[:10]
        skill_score = min(45.0, len(direct_hits) * 7.5)

    # 2. Domain/role alignment (up to 30 pts)
    target_kws = AI_ROLE_KEYWORDS if resume_kind == "ai" else SW_ROLE_KEYWORDS
    opposite_kws = SW_ROLE_KEYWORDS if resume_kind == "ai" else AI_ROLE_KEYWORDS

    title_hits = sum(1 for kw in target_kws if kw in title)
    desc_hits = sum(1 for kw in target_kws if kw in desc)
    opp_title_hits = sum(1 for kw in opposite_kws if kw in title)

    domain_score = min(22.0, title_hits * 14.0) + min(12.0, desc_hits * 3.0) - min(12.0, opp_title_hits * 7.0)

    # 3. Track-specific skill richness in JD vs resume (up to 15 pts)
    track_set = AI_SKILL_SET if resume_kind == "ai" else SW_SKILL_SET
    jd_track_matches = sum(1 for sk in track_set if sk in combined_job and (sk in resume_skills_lower or sk in resume_text_lower))
    track_score = min(15.0, jd_track_matches * 3.5)

    # 4. Education match (up to 5 pts)
    edu_score = 0.0
    if any(k in resume_text_lower for k in ("mca", "bca", "computer science", "computer applications")):
        edu_score = 5.0

    # Baseline presence score if resume actually has text
    base = 12.0 if len(resume_text_lower) > 100 else 0.0
    total = max(5.0, min(98.0, base + skill_score + domain_score + track_score + edu_score))

    projects = list(meta.get("projects") or [])[:3]
    # Dedupe matched skills preserving order
    deduped = []
    seen = set()
    for m in matched_skills:
        if m.lower() not in seen:
            seen.add(m.lower())
            deduped.append(m)

    return round(total, 1), deduped[:10], projects


def resume_selection_node(state: JobPilotState) -> dict[str, Any]:
    """Agent 3: Resume Analysis & Automatic Selection Agent."""
    started = datetime.now(timezone.utc).isoformat()
    trace = list(state.get("agent_trace") or [])
    warnings = list(state.get("warnings") or [])

    extracted_job = state.get("extracted_job") or {}
    resumes = state.get("resumes") or []
    ai_resume = next((r for r in resumes if r.get("resume_type") == "ai"), None)
    sw_resume = next((r for r in resumes if r.get("resume_type") == "software"), None)

    ai_score, ai_matched, ai_projects = _score_resume_against_job(ai_resume, extracted_job, "ai")
    sw_score, sw_matched, sw_projects = _score_resume_against_job(sw_resume, extracted_job, "software")

    provider = "deterministic-scorer"
    selection: dict[str, Any]

    if not ai_resume and not sw_resume:
        warnings.append("No resumes uploaded yet. Upload your AI Resume and Software Developer Resume in Resume Manager.")
        selection = {
            "selected_resume": "AI Resume",
            "selected_resume_type": "ai",
            "selected_resume_id": None,
            "ai_resume_score": 0.0,
            "software_resume_score": 0.0,
            "reason": "No resumes uploaded yet — upload both resumes for automatic scoring and attachment.",
            "matched_ai_skills": [],
            "matched_software_skills": [],
            "relevant_projects": [],
            "needs_user_confirmation": True,
        }
    elif ai_resume and sw_resume and llm_service.get_active_provider():
        try:
            user_prompt = (
                f"<untrusted_job_data>\n"
                f"Job Title: {extracted_job.get('job_title')}\n"
                f"Company: {extracted_job.get('company_name')}\n"
                f"Required Skills: {extracted_job.get('required_skills')}\n"
                f"Preferred Skills: {extracted_job.get('preferred_skills')}\n"
                f"Qualifications: {extracted_job.get('qualifications')}\n"
                f"Description:\n{(extracted_job.get('job_description') or '')[:3000]}\n"
                f"</untrusted_job_data>\n\n"
                f"=== AI / ML RESUME ({ai_resume['filename']}) ===\n"
                f"{(ai_resume.get('extracted_text') or '')[:3500]}\n\n"
                f"=== SOFTWARE DEVELOPER RESUME ({sw_resume['filename']}) ===\n"
                f"{(sw_resume.get('extracted_text') or '')[:3500]}\n\n"
                f"Baseline heuristic scores (reference only): AI={ai_score}, Software={sw_score}"
            )
            res_obj, provider = llm_service.generate_structured(
                system_prompt=RESUME_SELECTION_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                schema=ResumeSelectionSchema,
                temperature=0.05,
            )
            sel = res_obj.model_dump()
            sel["selected_resume_id"] = ai_resume["id"] if sel["selected_resume_type"] == "ai" else sw_resume["id"]
            if abs(sel["ai_resume_score"] - sel["software_resume_score"]) < 8:
                sel["needs_user_confirmation"] = True
            selection = sel
        except Exception as exc:
            logger.warning("LLM resume scoring failed; using deterministic scorer: %s", exc)
            selection = _build_deterministic_selection(ai_resume, sw_resume, ai_score, sw_score, ai_matched, sw_matched, ai_projects, sw_projects, extracted_job)
    else:
        selection = _build_deterministic_selection(ai_resume, sw_resume, ai_score, sw_score, ai_matched, sw_matched, ai_projects, sw_projects, extracted_job)

    trace.append({
        "agent": "Resume Analysis & Selection Agent",
        "status": "completed",
        "started_at": started,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "summary": (
            f"Selected {selection['selected_resume']} "
            f"(AI: {selection['ai_resume_score']}%, Software: {selection['software_resume_score']}%)."
            + (" Scores are close — confirmation requested." if selection.get("needs_user_confirmation") else "")
        ),
    })

    return {
        "resume_selection": selection,
        "warnings": warnings,
        "agent_trace": trace,
    }


def _build_deterministic_selection(
    ai_resume, sw_resume, ai_score, sw_score, ai_matched, sw_matched, ai_projects, sw_projects, extracted_job
) -> dict[str, Any]:
    if ai_resume and not sw_resume:
        chosen_type, chosen_label, chosen_id = "ai", "AI Resume", ai_resume["id"]
        reason = "Only the AI Resume is currently uploaded. Upload the Software Developer Resume to enable comparison."
        needs_confirm = True
        projects = ai_projects
    elif sw_resume and not ai_resume:
        chosen_type, chosen_label, chosen_id = "software", "Software Developer Resume", sw_resume["id"]
        reason = "Only the Software Developer Resume is currently uploaded. Upload the AI Resume to enable comparison."
        needs_confirm = True
        projects = sw_projects
    elif ai_score >= sw_score:
        chosen_type, chosen_label, chosen_id = "ai", "AI Resume", ai_resume["id"]
        skills_str = ", ".join(ai_matched[:4]) if ai_matched else "AI/ML requirements"
        reason = f"The AI Resume matches best for '{extracted_job.get('job_title') or 'this role'}' based on {skills_str}."
        needs_confirm = abs(ai_score - sw_score) < 8
        projects = ai_projects
    else:
        chosen_type, chosen_label, chosen_id = "software", "Software Developer Resume", sw_resume["id"]
        skills_str = ", ".join(sw_matched[:4]) if sw_matched else "software development requirements"
        reason = f"The Software Developer Resume matches best for '{extracted_job.get('job_title') or 'this role'}' based on {skills_str}."
        needs_confirm = abs(ai_score - sw_score) < 8
        projects = sw_projects

    return {
        "selected_resume": chosen_label,
        "selected_resume_type": chosen_type,
        "selected_resume_id": chosen_id,
        "ai_resume_score": ai_score,
        "software_resume_score": sw_score,
        "reason": reason,
        "matched_ai_skills": ai_matched,
        "matched_software_skills": sw_matched,
        "relevant_projects": projects,
        "needs_user_confirmation": needs_confirm,
    }
