from app.utils.parser import parse_resume
from app.utils.recommender import generate_smart_suggestions
import json

# Mock resume text
mock_resume_text = """
Sarah Chen
Senior Data Analyst with 6 years experience.
Skills: Python, SQL, Tableau, AWS, Docker, Machine Learning.
Previous roles: Data Analyst at TechCorp, Junior Developer at StartupX.
Education: BSc Computer Science, UT Austin.
"""

print("--- Running IntelliMatch NLP Model ---")
# Simulating a file upload (as bytes)
resume_data = parse_resume(mock_resume_text.encode(), "sarah_resume.txt")

print("\n1. Extracted Entities:")
print(f"   Skills:     {', '.join(resume_data['skills'])}")
print(f"   Exp Years:  {resume_data['experience_years']}")
print(f"   Titles:     {', '.join(resume_data['job_titles'])}")

print("\n2. Generating Smart Suggestions:")
suggestions = generate_smart_suggestions(resume_data)

print(f"   Ideal Roles:     {', '.join(suggestions['suggested_titles'])}")
print(f"   Ideal Companies: {', '.join(suggestions['suggested_companies'])}")

print("\n3. Full Parsed Data (JSON):")
print(json.dumps(resume_data, indent=2))
print("\n--- Model Execution Complete ---")
