import json
import os
import re
from typing import List, Dict, Any
from datetime import datetime
import google.genai as genai
from dotenv import load_dotenv

# ================== CONFIG ==================
load_dotenv()

api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise ValueError("API Key not found! Please check your .env file.")

client = genai.Client(api_key=api_key)
MODEL_NAME = "gemini-2.5-pro"


# ================== AI EVALUATOR ==================
class AIEvaluator:
    

    def quantitative_check(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        results = payload.get("test_case_results", [])
        total = len(results)
        passed = sum(1 for r in results if r.get("passed"))

        # pass_rate = (passed / total) * 100 if total else 0

        if payload.get("syntax_error"):
            return {
                "status": "Syntax Error",
                "passed_tests": 0,
                "total_tests": total
                # "pass_rate": 0
            }

        status = "Completed" if passed == total else "Partial Pass"
        if payload.get("runtime_error"):
            status = "Runtime Error"

        return {
            "status": status,
            "passed_tests": passed,
            "total_tests": total
            # "pass_rate": pass_rate
        }

    # def quantitative_check(self, payload: Dict[str, Any]) -> Dict[str, Any]:
    #     results = payload.get("test_case_results", {})
    #     passed = results.get("passed", 0)
    #     total = results.get("total", 0)

    #     if payload.get("syntax_error"):
    #         return {"status": "Syntax Error", "passed_tests": 0, "total_tests": total}
    #     if payload.get("runtime_error"):
    #         return {"status": "Runtime Error", "passed_tests": passed, "total_tests": total}

    #     status = "Completed" if passed == total else "Partial Pass"
    #     return {"status": status, "passed_tests": passed, "total_tests": total}

    # ================== AI SCORING PROMPT ==================
    def ai_scoring(self, payload: Dict[str, Any], quant: Dict[str, Any]) -> Dict[str, Any]:

        prompt = f"""
You are an AI Code Evaluator. Analyze this code submission and provide detailed scoring.

### TEST CASE INFO
Passed Tests: {quant["passed_tests"]}
Total Tests: {quant["total_tests"]}

### QUESTION
{payload.get("question", "N/A")}

### USER CODE
```{payload.get("language", "python")}
{payload.get("User_code", "")}
```

### SCORING RULES
1. TOTAL SCORE = 100 points
2. Breakdown:
   - Test Case Performance (60 points): {quant["passed_tests"]}/{quant["total_tests"]} * 60
   - Logic Correctness (10 points): Code logic, edge cases, correctness
   - Efficiency (10 points): Time/space complexity
   - Syntax & Readability (15 points): Code quality, naming, structure
   - Robustness (5 points): Error handling

### OUTPUT STRICT JSON (no markdown):
{{
  "quantitative_scores": {{
    "final_score": number (0-100),
    "breakdown": {{
      "test_cases": {{"passed": {quant["passed_tests"]}, "total": {quant["total_tests"]}}},
      "ai_eval": {{
        "logic_score": number (0-10),
        "efficiency_score": number (0-10),
        "syntax_score": number (0-15),
        "robustness_score": number (0-5)
      }}
    }}
  }},
  "code_analysis": {{
    "time_complexity": "O(...)",
    "space_complexity": "O(...)",
    "code_quality": "brief review",
    "corrected_code": "improved version or empty string",
    "error_analysis": "error details or 'None'"
  }},
  "candidate_feedback": {{
    "strengths": ["strength1", "strength2"],
    "weaknesses": ["weakness1"],
    "improvements": ["improvement1", "improvement2"]
  }}
}}
"""
        return self._call_ai(prompt)

    # ================== RECRUITER FEEDBACK ==================
    def feedback(self, final_score: float, quant: dict, question: str, user_code: str, language: str):

        prompt = f"""
You are a Senior Hiring Manager evaluating a coding assessment.

### SUBMISSION DETAILS
Question: {question}
Language: {language}
Final Score: {final_score}/100
Tests Passed: {quant["passed_tests"]}/{quant["total_tests"]}

### CODE SUBMITTED
```{language}
{user_code}
```

### TASK
Provide a 2-3 sentence final feedback: Would you hire this candidate based on this question?

### OUTPUT STRICT JSON:
{{
  "final_feedback": "Your 2-3 sentence evaluation"
}}
"""
        return self._call_ai(prompt)
    
     # ================== FINAL FEEDBACK FOR MULTIPLE QUESTIONS ==================
    def final_feedback_summary(self, reports: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Generate a single final feedback for all questions together.
        """
        summary_lines = []
        for i, r in enumerate(reports, 1):
            score = r.get("quantitative_scores", {}).get("final_score", 0)
            summary_lines.append(f"Q{i}: {score}/100")
        
        summary_text = ", ".join(summary_lines)

        prompt = f"""
You are a Senior Hiring Manager reviewing a complete coding assessment.

### OVERALL PERFORMANCE
{summary_text}

### TASK
Provide a final 3-4 sentence summary: Should this candidate move forward in the hiring process?

### OUTPUT STRICT JSON:
{{
  "final_feedback": "Your 3-4 sentence overall evaluation"
}}
"""
        return self._call_ai(prompt)

    def _call_ai(self, prompt: str) -> Dict[str, Any]:
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=prompt
            )

            raw = response.text.strip()
            # Remove markdown code blocks if present
            match = re.search(r"```(?:json)?\s*(.*?)\s*```", raw, re.DOTALL)
            if match:
                raw = match.group(1)

            return json.loads(raw)

        except Exception as e:
            print(f"❌ AI API Error: {e}")
            return {"error": str(e)}

# ================== REPORT GENERATOR ==================
class ReportGenerator:

    def __init__(self):
        self.evaluator = AIEvaluator()
        os.makedirs("reports", exist_ok=True)

    def generate_single_report(
        self,
        language: str,
        questionId: str,
        question: str,
        # question: str,
        user_code: str,
        test_case_results: List,
        syntax_error: bool = False,
        runtime_error: bool = False
    ) -> Dict[str, Any]:

        payload = {
            "question": question,
            # "question": question,
            "language": language,
            "questionId": questionId,
            "User_code": user_code,
            "test_case_results": test_case_results,
            "syntax_error": syntax_error,
            "runtime_error": runtime_error
        }

        # Quantitative check
        quant = self.evaluator.quantitative_check(payload)

        # AI Scoring with complete structure
        ai_result = self.evaluator.ai_scoring(payload, quant)
        
        # Extract scores safely
        quantitative_scores = ai_result.get("quantitative_scores", {
            "final_score": 0,
            "breakdown": {
                "test_cases": {"passed": 0, "total": 0},
                "ai_eval": {
                    "logic_score": 0,
                    "efficiency_score": 0,
                    "syntax_score": 0,
                    "robustness_score": 0
                }
            }
        })
        
        code_analysis = ai_result.get("code_analysis", {
            "time_complexity": "N/A",
            "space_complexity": "N/A",
            "code_quality": "No analysis available",
            "corrected_code": "",
            "error_analysis": "None"
        })
        
        candidate_feedback = ai_result.get("candidate_feedback", {
            "strengths": [],
            "weaknesses": [],
            "improvements": []
        })

        final_score = quantitative_scores.get("final_score", 0)

        # Recruiter Feedback
        feedback = self.evaluator.feedback(
            final_score=final_score,
            quant=quant,
            language=language,
            question=question,
            user_code=user_code
        )

        # ✅ COMPLETE REPORT STRUCTURE
        report = {
            "meta": {
                "questionId": questionId,
                "question": question,
                "language": language,
                "user_code": user_code
            },
            "quantitative_scores": quantitative_scores,
            "code_analysis": code_analysis,
            "candidate_feedback": candidate_feedback,
            "recruiter_feedback": feedback.get("final_feedback", ""),
            "timestamp": datetime.now().isoformat()
        }

        # Save to file
        filename = f"reports/report_{questionId}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(filename, "w") as f:
            json.dump(report, f, indent=4)

        return report

    def generate_multi_report(self, reports: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate overall feedback for multiple questions"""
        final_feedback = self.evaluator.final_feedback_summary(reports)

        return {
            "overall_feedback": final_feedback.get("final_feedback", "")
        }