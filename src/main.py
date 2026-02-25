import io
import json
import os
import random
import re
import time
from typing import List, Dict, Any, Optional
from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pypdf import PdfReader
from docx import Document
import uvicorn

from language_router import run_in_sandbox
from report import ReportGenerator

import google.genai as genai
from dotenv import load_dotenv


# ================== CONFIG ==================
load_dotenv()


api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
    raise ValueError("API Key not found! Please check your .env file.")


client = genai.Client(api_key=api_key)
MODEL_NAME = "gemini-2.5-pro"


app = FastAPI(title="AI Coding Skill Assessment Agent")


app.add_middleware(
   CORSMiddleware,
   allow_origins=["*"],
   allow_credentials=True,
   allow_methods=["*"],
   allow_headers=["*"],
)


# --- Request Models ---
class CodeSubmission(BaseModel):
   questionId: str
   question: str
   code: str
   language: str
   testCases:Optional[List[Dict]]=[]


class BulkSubmission(BaseModel):
   candidateName: str
   submissions: List[CodeSubmission]
   resumeText: Optional[str] = ""
   jdText: Optional[str] = ""


# ✅ Added missing models (required for /submit-assessment)
class QuestionSubmission(BaseModel):
    questionId: str
    question: str
    code: str
    testCases: List[Dict]

class AssessmentSubmission(BaseModel):
    language: str
    timeRemaining: Optional[str] = ""
    questions: List[QuestionSubmission]


def extract_text_from_file(file_content: bytes, filename: str) -> str:
   """Extracts text from PDF, DOCX, or TXT files"""
   text = ""
   try:
       if filename.lower().endswith(".pdf"):
           reader = PdfReader(io.BytesIO(file_content))
           for page in reader.pages:
               text += page.extract_text() + "\n"
       elif filename.lower().endswith(".docx"):
           doc = Document(io.BytesIO(file_content))
           for para in doc.paragraphs:
               text += para.text + "\n"
       elif filename.lower().endswith(".txt"):
           text = file_content.decode('utf-8', errors='ignore')
   except Exception as e:
       print(f"❌ Extraction error: {e}")
       return ""
   return text.strip()


def auto_parse_testcase(testcase: Dict) -> Dict:
   """Parses a test case and adds parsed input/output"""
   raw_input = testcase.get("input", "")
   raw_output = testcase.get("output", "")
 
   try:
       parsed_input = eval(f"({raw_input})")
       parsed_input = list(parsed_input) if isinstance(parsed_input, tuple) else [parsed_input]
   except:
       parsed_input = [raw_input]
 
   try:
       if str(raw_output).lower() in ["true", "false"]:
           parsed_output = str(raw_output).lower() == "true"
       else:
           parsed_output = eval(str(raw_output))
   except:
       parsed_output = raw_output
 
   return {
       "input": raw_input,
       "output": raw_output,
       "parsedInput": parsed_input,
       "parsedOutput": parsed_output
   }


def generate_sample_test_cases() -> List[Dict]:
   """Generates generic test cases as fallback"""
   return [
       {"input": "[1,2,3]", "output": "[1,2,3]", "parsedInput": [[1,2,3]], "parsedOutput": [1,2,3]},
       {"input": "[]", "output": "[]", "parsedInput": [[]], "parsedOutput": []}
   ]


def generate_questions_with_gemini(resume_text: str, jd_text: str, num_questions: int = 3) -> List[Dict]:
   """
   Uses Gemini AI to generate personalized coding questions based on experience level
   """

   try:
     
       prompt = f"""You are an expert technical interviewer creating coding assessment questions.


**CANDIDATE RESUME:**
{resume_text}



**JOB DESCRIPTION:**
{jd_text}


CRITICAL REQUIREMENTS:
1. You MUST generate EXACTLY 3 coding questions
2. Questions MUST match the candidate's experience level from the resume
3. Experience mapping:

   * Fresher / Entry Level (0–1 years):
     - Basic programming logic
     - Single-step data transformation
     - Flat in-memory data structures
     - Include edge cases, duplicates, or small aggregation logic

   * Mid Level (2–4 years):
     - Problem solving with multiple approaches
     - Combination of operations (filter, group, aggregate)
     - Optimization and edge case handling
     - Moderate data aggregation and transformation

   * Senior Level (5+ years):
     - Complex algorithms
     - Scalability and performance considerations
     - Multi-level grouping or aggregation
     - Real-world data processing logic
4. Question Style Constraint (MANDATORY):
   - Use ONLY in-memory data structures such as arrays, lists, maps, objects, or JSON-like data.
   - Focus ONLY on data transformation problems:
     grouping, filtering, sorting, counting, merging, flattening, aggregation.
   - DO NOT include:
     database access, SQL, file handling, APIs, external systems, or framework-specific tasks.
5. Language Constraint (MANDATORY):
   - Questions MUST be language-agnostic and solvable in:
     Python, C, C++, and Java.
   - Do NOT rely on language-specific libraries, shortcuts, or built-in functions.
   - Use only fundamental programming constructs common across all languages:
     loops, conditional statements, basic data structures.
6.  Assessment Format Constraint:
   - Questions must resemble real online coding tests .
   - Practical business-data transformation logic only.     
7. DO NOT include hints - candidates should solve independently


**TASK:**
Generate exactly 3 personalized coding questions that:
1. Match the candidate's experience and skills from resume
2. Are directly relevant to the job requirements
3. Test practical problem-solving abilities appropriate to their level
4. Include multiple test cases for validation
5. Progress appropriately in complexity for their experience level
6. NO HINTS PROVIDED - candidates work independently




**OUTPUT FORMAT (JSON only, no markdown):**
{{
 "questions": [
   {{
     "id": "uniqueFunctionName1",
     "title": "Question 1 Title",
     "category": "Data Structures",
     "description": "Clear problem statement with examples and constraints. Include: Problem description, at least 2 examples with explanations, constraints list.",
     "functionName": "functionName1",
     "testCases": [
       {{"input": "test input as string", "output": "expected output as string"}},
       {{"input": "test input 2", "output": "expected output 2"}},
       {{"input": "test input 3", "output": "expected output 3"}},
       {{"input": "edge case input", "output": "edge case output"}}
     ]
   }},
   {{
     "id": "uniqueFunctionName2",
     "title": "Question 2 Title",
     "category": "Algorithms",
     "description": "Clear problem statement with examples and constraints",
     "functionName": "functionName2",
     "testCases": [
       {{"input": "test input as string", "output": "expected output as string"}},
       {{"input": "test input 2", "output": "expected output 2"}},
       {{"input": "test input 3", "output": "expected output 3"}},
       {{"input": "edge case input", "output": "edge case output"}}
     ]
   }},
   {{
     "id": "uniqueFunctionName3",
     "title": "Question 3 Title",
     "category": "Problem Solving",
     "description": "Clear problem statement with examples and constraints",
     "functionName": "functionName3",
     "testCases": [
       {{"input": "test input as string", "output": "expected output as string"}},
       {{"input": "test input 2", "output": "expected output 2"}},
       {{"input": "test input 3", "output": "expected output 3"}},
       {{"input": "edge case input", "output": "edge case output"}}
     ]
   }}
 ]
}}




**REQUIREMENTS:**
- You MUST return EXACTLY 3 questions in the questions array
- Each question must have 4-6 test cases including edge cases
- Questions should be appropriate for experience_level candidates
- Make descriptions clear, professional, and include examples
- Function names should be camelCase
- Return ONLY valid JSON, no extra text or markdown
- DO NOT include markdown code blocks or backticks
- DO NOT include any difficulty field, level field, or hints field
- NO HINTS - candidates solve independently"""




       print("🤖 Sending request to Gemini...")
       response = client.models.generate_content(
           model='gemini-2.5-pro',
           contents=prompt
       )
     
       response_text = response.text.strip()
     
       response_text = re.sub(r'^```json\s*', '', response_text)
       response_text = re.sub(r'\s*```$', '', response_text)
       response_text = response_text.strip()
     
       try:
           ai_response = json.loads(response_text)
           questions = ai_response.get("questions", [])
         
           if not questions:
               print("AI returned empty questions.")
               return []
         
           processed_questions = []
           for q in questions[:num_questions]:
               test_cases = []
               for tc in q.get("testCases", []):
                   parsed_tc = auto_parse_testcase(tc)
                   test_cases.append(parsed_tc)
             
               question_obj = {
                   "id": q.get("id", f"question_{random.randint(1000, 9999)}"),
                   "title": q.get("title", "Coding Challenge"),
                   "category": q.get("category", "General"),
                   "description": q.get("description", "Solve the coding problem."),
                   "functionName": q.get("functionName", q.get("id", "solution")),
                   "testCases": test_cases if test_cases else generate_sample_test_cases()
               }
               processed_questions.append(question_obj)
         
           print(f"Generated {len(processed_questions)} AI-powered questions")
           return processed_questions
         
       except json.JSONDecodeError as e:
           print(f"JSON parse error: {e}")
           print(f"Response text: {response_text[:500]}")
           return []
 
   except Exception as e:
       print(f"❌ Gemini API error: {e}")
       return []




# --- API Endpoints ---




@app.get("/")
async def root():
   return {"status": "active", "service": "AI Coding Assessment Agent"}




@app.get("/health")
async def health_check():
   return {
       "status": "healthy",
       "timestamp": time.time()
   }




@app.post("/analyze-application")
async def analyze_application(
   resume: UploadFile = File(...),
   jd: UploadFile = File(...)
):
   """
   Analyzes resume and job description to generate personalized coding questions.
   """
   # Validate file formats
   valid_extensions = ('.pdf', '.docx', '.txt')
   if not resume.filename.lower().endswith(valid_extensions):
       raise HTTPException(status_code=400, detail="Invalid Resume format")
   if not jd.filename.lower().endswith(valid_extensions):
       raise HTTPException(status_code=400, detail="Invalid JD format")
 
   try:
       # Read and extract text
       resume_content = await resume.read()
       jd_content = await jd.read()
     
       resume_text = extract_text_from_file(resume_content, resume.filename)
       jd_text = extract_text_from_file(jd_content, jd.filename)
     
       if not resume_text or not jd_text:
           raise HTTPException(status_code=400, detail="Failed to extract text from files")
     
       print(f"Extracted text. Resume: {len(resume_text)} chars, JD: {len(jd_text)} chars")
     
       # Generate questions directly
       questions = generate_questions_with_gemini(resume_text, jd_text)
     
       if not questions:
           raise HTTPException(status_code=500, detail="Failed to generate questions")
     
       return {
           "status": "success",
           "questions": questions,
           "ai_powered": True
       }
 
   except HTTPException:
       raise
   except Exception as e:
       print(f"Error: {str(e)}")
       raise HTTPException(status_code=500, detail=str(e))




@app.post("/submit-answer")
async def submit_answer(payload: dict):
   """
   Legacy endpoint - saves individual answer submission.
   Use /evaluate-code for detailed evaluation.
   """
   print(f"Code submitted for: {payload.get('questionId', 'unknown')}")
   print(f"Language: {payload.get('language', 'javascript')}")
   print(f"Code length: {len(payload.get('code', ''))} characters")
 
   return {
       "status": "success",
       "message": "Code submission received",
       "questionId": payload.get("questionId")
   }


@app.post("/run")
def run_code_api(req: CodeSubmission):
    print("\n" + "="*60)
    print("🚀 /run ENDPOINT CALLED")
    print("="*60)
    print(f"📝 Question ID: {req.questionId}")
    print(f"🔤 Language: {req.language}")
    print(f"📋 Test Cases Count: {len(req.testCases)}")
    print(f"💻 Code Length: {len(req.code)} chars")
    print(f"📄 Code Preview:\n{req.code[:300]}\n...")
    print("-"*60)
    
    try:
        print("⏳ Calling run_in_sandbox...")
        
        results = run_in_sandbox(
            req.language,
            req.code,
            req.questionId,
            req.testCases
        )
        
        print(f"✅ Sandbox returned {len(results)} results")
        
        test_case_results = []
        for i, r in enumerate(results):
            print(f"\nTest Case {i+1}:")
            print(f"  Input: {r['input']}")
            print(f"  Expected: {r['expected']}")
            print(f"  Actual: {r['actual']}")
            print(f"  Status: {'✅ PASSED' if r['passed'] else '❌ FAILED'}")
            
            test_case_results.append({
                "input": r["input"],
                "expected": r["expected"],
                "actual": r["actual"],
                "passed": r["passed"]
            })
        
        response_data = {
            "question": req.question,
            "results": test_case_results
        }
        
        print("\n📤 Sending Response:")
        print(json.dumps(response_data, indent=2))
        print("="*60 + "\n")
        
        return response_data

    except Exception as e:
        print(f"❌ ERROR in /run: {str(e)}")
        print(f"Error Type: {type(e).__name__}")
        import traceback
        print(f"Traceback:\n{traceback.format_exc()}")
        print("="*60 + "\n")
        return {"error": str(e)}




@app.post("/submit-assessment")
def submit_assessment(data: AssessmentSubmission):
    reports = []


    for q in data.questions:
        # 1. Sandbox
        results = run_in_sandbox(
            data.language,
            q.code,
            q.questionId,
            q.testCases
        )


        test_case_results = [
            {
                "input": r["input"],
                "expected": r["expected"],
                "actual": r["actual"],
                "passed": r["passed"]
            }
            for r in results
        ]
       
       
        # passed_count = sum(1 for r in results if r["Status"] is True)
        # total_count = len(results)


        # test_case_results = {
        #     "passed": passed_count,
        #     "total": total_count,
        #     "details": results
        # }


        # 2. AI Report
        report = ReportGenerator().generate_single_report(
            language=data.language,
            questionId=q.questionId,
            question=q.question,
            user_code=q.code,
            test_case_results=test_case_results,
            syntax_error=False,
            runtime_error=False
        )


        reports.append(report)
       
        # 3. Generate overall combine report
        overall= ReportGenerator().generate_multi_report(reports)


    return {
        "individual_reports":reports,
        "overall_report":overall
    }






if __name__ == "__main__":
   print("\n" + "="*60)
   print("Starting AI Coding Assessment Backend")
   print("="*60)
   print(f"Server: http://localhost:8000")
   print(f"API Docs: http://localhost:8000/docs")
   print("="*60 + "\n")
 
   uvicorn.run(
       "main:app",
       host="0.0.0.0",
       port=8000,
       reload=True
   )
