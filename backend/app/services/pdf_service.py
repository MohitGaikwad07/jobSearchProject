import hashlib
import re
import secrets
from pathlib import Path
from typing import Any

from app.core.config import RESUMES_DIR
from app.core.security import sanitize_filename

KNOWN_SKILLS = [
    # AI / ML
    "Machine Learning", "Deep Learning", "Generative AI", "GenAI", "LLM", "LLMs",
    "RAG", "Retrieval-Augmented Generation", "LangChain", "LangGraph", "AI Agents",
    "NLP", "Natural Language Processing", "Computer Vision", "PyTorch", "TensorFlow",
    "Scikit-learn", "Hugging Face", "Transformers", "OpenAI", "Gemini", "Prompt Engineering",
    "Vector Databases", "FAISS", "ChromaDB", "Pinecone", "Embeddings", "Fine-tuning",
    "Pandas", "NumPy", "Matplotlib", "Seaborn", "Data Science", "Statistics", "XGBoost",
    # Software / Web / Backend
    "Java", "Python", "JavaScript", "TypeScript", "C++", "C", "SQL", "PostgreSQL", "MySQL",
    "SQLite", "MongoDB", "Redis", "Django", "Django REST Framework", "FastAPI", "Flask",
    "Spring Boot", "React", "React.js", "Next.js", "Node.js", "Express", "HTML", "CSS",
    "Tailwind CSS", "REST API", "GraphQL", "Docker", "Kubernetes", "AWS", "GCP", "Azure",
    "Git", "GitHub", "Linux", "CI/CD", "Data Structures and Algorithms", "DSA", "OOP",
    "System Design", "Microservices", "Celery", "Playwright",
]

AI_SKILL_SET = {
    "machine learning", "deep learning", "generative ai", "genai", "llm", "llms",
    "rag", "retrieval-augmented generation", "langchain", "langgraph", "ai agents",
    "nlp", "natural language processing", "computer vision", "pytorch", "tensorflow",
    "scikit-learn", "hugging face", "transformers", "openai", "gemini", "prompt engineering",
    "vector databases", "faiss", "chromadb", "pinecone", "embeddings", "fine-tuning",
    "pandas", "numpy", "data science", "xgboost", "matplotlib", "seaborn", "statistics",
}

SW_SKILL_SET = {
    "java", "python", "javascript", "typescript", "c++", "sql", "postgresql", "mysql",
    "sqlite", "mongodb", "redis", "django", "django rest framework", "fastapi", "flask",
    "spring boot", "react", "react.js", "next.js", "node.js", "express", "html", "css",
    "tailwind css", "rest api", "graphql", "docker", "kubernetes", "aws", "gcp", "azure",
    "git", "github", "linux", "ci/cd", "data structures and algorithms", "dsa", "oop",
    "system design", "microservices",
}


def extract_text_from_pdf_bytes(content: bytes) -> tuple[str, int]:
    """Extract full text and page count from PDF bytes using PyMuPDF."""
    import pymupdf

    doc = pymupdf.open(stream=content, filetype="pdf")
    try:
        pages_text = []
        for page in doc:
            pages_text.append(page.get_text("text"))
        full_text = "\n\n".join(t.strip() for t in pages_text if t.strip())
        return full_text.strip(), len(doc)
    finally:
        doc.close()


def extract_skills_from_text(text: str) -> list[str]:
    lower = (text or "").lower()
    found = []
    seen = set()
    for skill in KNOWN_SKILLS:
        key = skill.lower()
        # Use word-boundary matching to avoid false positives like 'C' in words
        pattern = r"(?<![A-Za-z0-9])" + re.escape(key) + r"(?![A-Za-z0-9])"
        if key in {"c++"}:
            pattern = r"(?<![A-Za-z0-9])c\+\+(?![A-Za-z0-9])"
        if re.search(pattern, lower) and key not in seen:
            seen.add(key)
            found.append(skill)
    return found


def extract_projects_from_text(text: str) -> list[str]:
    """Extract concise project lines/titles from a resume's PROJECTS section."""
    if not text:
        return []
    lines = [line.strip(" \t•▪*-|") for line in text.splitlines() if line.strip()]
    projects = []
    in_projects = False
    section_headers = re.compile(
        r"^(education|experience|work experience|internships?|skills?|technical skills?|certifications?|achievements?|awards?|summary|objective|publications?|languages?)\b",
        re.IGNORECASE,
    )
    project_header = re.compile(r"^(projects?|academic projects?|key projects?|personal projects?|selected projects?)\b", re.IGNORECASE)

    for line in lines:
        if len(line) < 40 and project_header.match(line):
            in_projects = True
            continue
        if in_projects and len(line) < 40 and section_headers.match(line):
            break
        if in_projects:
            # Heuristic for project title lines (not long bullet prose)
            if 6 <= len(line) <= 120 and not line.endswith("."):
                # Filter out pure tech stack lines
                if line.lower().startswith(("tech:", "technologies:", "tools:", "stack:")):
                    continue
                projects.append(line)
            if len(projects) >= 6:
                break
    return projects


def extract_education_snippets(text: str) -> list[str]:
    if not text:
        return []
    edu = []
    for line in text.splitlines():
        clean = line.strip()
        if not clean:
            continue
        if re.search(r"\b(mca|bca|b\.?tech|m\.?tech|b\.?sc|master of computer|bachelor of computer|202\d)\b", clean, re.IGNORECASE):
            if len(clean) <= 140:
                edu.append(clean)
        if len(edu) >= 5:
            break
    return edu


def parse_resume_metadata(text: str) -> dict[str, Any]:
    skills = extract_skills_from_text(text)
    projects = extract_projects_from_text(text)
    education = extract_education_snippets(text)
    word_count = len((text or "").split())
    emails = sorted(set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text or "")))
    return {
        "skills": skills,
        "ai_skills": [s for s in skills if s.lower() in AI_SKILL_SET],
        "software_skills": [s for s in skills if s.lower() in SW_SKILL_SET],
        "projects": projects,
        "education": education,
        "emails": emails,
        "word_count": word_count,
    }


def save_resume_file(user_id: int, resume_type: str, original_filename: str, content: bytes) -> tuple[str, Path, str]:
    safe_name = sanitize_filename(original_filename)
    if not safe_name.lower().endswith(".pdf"):
        safe_name += ".pdf"
    stored_filename = f"u{user_id}_{resume_type}_{secrets.token_hex(6)}_{safe_name}"
    dest_path = RESUMES_DIR / stored_filename
    dest_path.write_bytes(content)
    sha256_hash = hashlib.sha256(content).hexdigest()
    return stored_filename, dest_path, sha256_hash


def delete_resume_file(file_path: str) -> None:
    try:
        p = Path(file_path).resolve()
        if str(p).startswith(str(RESUMES_DIR.resolve())) and p.exists():
            p.unlink()
    except Exception:
        pass


def save_resume_to_gridfs(db, filename: str, content: bytes, metadata: dict[str, Any] | None = None) -> str:
    """Persist PDF bytes permanently inside MongoDB GridFS (survives container restarts)."""
    import gridfs

    fs = gridfs.GridFS(db, collection="resumes_fs")
    file_id = fs.put(
        content,
        filename=filename,
        content_type="application/pdf",
        metadata=metadata or {},
    )
    return str(file_id)


def read_resume_bytes(db, resume_doc: dict[str, Any]) -> bytes:
    """Read PDF bytes from MongoDB GridFS first (persistent), falling back to local disk."""
    gridfs_id = resume_doc.get("gridfs_file_id")
    if gridfs_id:
        try:
            import gridfs
            from bson import ObjectId

            fs = gridfs.GridFS(db, collection="resumes_fs")
            grid_out = fs.get(ObjectId(gridfs_id))
            return grid_out.read()
        except Exception:
            pass

    file_path = resume_doc.get("file_path") or ""
    if file_path:
        p = Path(file_path)
        if p.exists():
            return p.read_bytes()

    raise FileNotFoundError(f"Resume PDF not found in MongoDB GridFS or disk: {resume_doc.get('filename', 'resume.pdf')}")


def delete_resume_from_gridfs(db, gridfs_file_id: str | None) -> None:
    if not gridfs_file_id:
        return
    try:
        import gridfs
        from bson import ObjectId

        fs = gridfs.GridFS(db, collection="resumes_fs")
        fs.delete(ObjectId(gridfs_file_id))
    except Exception:
        pass
