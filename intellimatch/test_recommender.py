from app.utils.recommender import generate_smart_suggestions

# Mock resume data
test_resumes = [
    {
        "name": "Sarah Chen (Data/Backend)",
        "data": {
            "skills": ["Python", "SQL", "Excel", "pandas", "Git"],
            "experience_years": 3.0,
            "job_titles": ["Data Analyst", "Junior Python Developer"]
        }
    },
    {
        "name": "Marcus Reid (AI/ML)",
        "data": {
            "skills": ["TensorFlow", "PyTorch", "Python", "Deep Learning", "Keras"],
            "experience_years": 6.0,
            "job_titles": ["ML Engineer", "Researcher"]
        }
    },
    {
        "name": "Emma Johnson (Frontend)",
        "data": {
            "skills": ["React", "TypeScript", "Next.js", "Tailwind", "CSS"],
            "experience_years": 1.5,
            "job_titles": ["Junior Frontend Developer"]
        }
    }
]

print("--- Smart Suggestion Engine Test ---")
for tr in test_resumes:
    suggestions = generate_smart_suggestions(tr["data"])
    print(f"\nCandidate: {tr['name']}")
    print(f"  Suggested Titles:    {', '.join(suggestions['suggested_titles'])}")
    print(f"  Suggested Companies: {', '.join(suggestions['suggested_companies'])}")
print("\n--- Test Complete ---")
