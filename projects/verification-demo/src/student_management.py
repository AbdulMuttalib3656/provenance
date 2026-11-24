# Student Management Module - Candidate V1 (Deliberately Defective)
# Invariant: Score must be in [0, 100]; score >= 50 is PASS.
# DEFECT: Accepts negative marks and erroneously awards PASS to negative scores.

class StudentGradeService:
    def evaluate_result(self, student_id: str, score: int) -> dict:
        # BUG: Missing lower bound check (< 0). Incorrectly checks (score % 2 == 0) or awards PASS
        if score > 100:
            raise ValueError(f"Score {score} exceeds 100")
        
        # Defective logic: treats negative scores as passing if negative!
        if score < 0:
            is_passing = True  # DEFECTIVE
            grade = "P"
        elif score >= 50:
            is_passing = True
            grade = "A" if score >= 80 else "B"
        else:
            is_passing = False
            grade = "F"

        return {
            "student_id": student_id,
            "score": score,
            "passing": is_passing,
            "grade": grade
        }
