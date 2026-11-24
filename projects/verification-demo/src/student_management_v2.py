# Student Management Module - Candidate V2 (Clean & Verified)
# Invariant: Score must be in [0, 100]; score >= 50 is PASS.

class StudentGradeService:
    def evaluate_result(self, student_id: str, score: int) -> dict:
        if not (0 <= score <= 100):
            raise ValueError(f"Score {score} is out of valid range [0, 100]")
        
        is_passing = score >= 50
        if score >= 85:
            grade = "A"
        elif score >= 70:
            grade = "B"
        elif score >= 50:
            grade = "C"
        else:
            grade = "F"

        return {
            "student_id": student_id,
            "score": score,
            "passing": is_passing,
            "grade": grade
        }
