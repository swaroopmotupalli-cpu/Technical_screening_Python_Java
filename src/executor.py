import subprocess
import tempfile
import os
import json
import uuid
from typing import List, Dict, Optional
from language_router import wrap_code,format_c_input

FIXED_PATH = r"D:/DATA SCIENCE/Main/Technical_Screening_Bot"

def run_docker_sandbox(language: str, code: str, input_data: str) -> str:
    """
    Executes code locally with input and returns output
    """
    print(f"\n🐳 === EXECUTOR DEBUG ===")
    print(f"Language: {language}")
    print(f"Input Data: {input_data[:200]}")
    # print(f"Code Length: {len(code)}")

    try:
        file_path = None

        # ---------- PYTHON ----------
        if language.lower() == "python":
            with tempfile.NamedTemporaryFile(delete=False, suffix=".py", mode='w') as f:
                f.write(code)
                file_path = f.name
            cmd = ["python3", file_path]

        # ---------- JAVASCRIPT ----------
        elif language.lower() == "javascript":
            os.makedirs(FIXED_PATH, exist_ok=True)
            file_name = f"Main_{uuid.uuid4().hex}.js"
            file_path = os.path.join(FIXED_PATH, file_name)
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(code)
            cmd = ["node", file_path]

        # ---------- JAVA ----------
        elif language.lower() == "java":
            base_dir = FIXED_PATH
            os.makedirs(base_dir, exist_ok=True)

            # code MUST be a dict here
            if not isinstance(code, dict):
                return json.dumps({"error": "Java code must be dict with solution & wrapper"})

            solution_code = code.get("solution")
            wrapper_code  = code.get("wrapper")

            if not isinstance(solution_code, str):
                return json.dumps({
                    "error": f"Solution code must be string, got {type(solution_code)}"
                })

            if not isinstance(wrapper_code, str):
                return json.dumps({
                    "error": f"Wrapper code must be string, got {type(wrapper_code)}"
                })

            # Clean old files
            for f in os.listdir(base_dir):
                if f.endswith(".java") or f.endswith(".class"):
                    os.remove(os.path.join(base_dir, f))

            # Write files
            with open(os.path.join(base_dir, "Solution.java"), "w", encoding="utf-8") as f:
                f.write(solution_code)

            with open(os.path.join(base_dir, "Main.java"), "w", encoding="utf-8") as f:
                f.write(wrapper_code)

            # Compile
            compile_proc = subprocess.run(
                ["javac", "Solution.java", "Main.java"],
                cwd=base_dir,
                capture_output=True,
                text=True
            )

            if compile_proc.returncode != 0:
                return json.dumps({"error": compile_proc.stderr.strip()})

            # Run
            run_proc = subprocess.run(
                ["java", "-cp", base_dir, "Main"],
                cwd=base_dir,
                input=input_data,
                capture_output=True,
                text=True,
                timeout=20,
            )
            return run_proc.stdout.strip()

        # ---------- C++ ----------
        elif language.lower() == "cpp":
            with tempfile.NamedTemporaryFile(delete=False, suffix=".cpp", mode='w') as f:
                f.write(code)
                file_path = f.name
            exe_file = file_path.replace('.cpp', '')
            compile_proc = subprocess.run(
                ["g++", file_path, "-o", exe_file],
                capture_output=True,
                text=True
            )
            if compile_proc.returncode != 0:
                return json.dumps({"error": compile_proc.stderr.strip()})
            cmd = [exe_file]

        # ---------- C ----------
        elif language.lower() == "c":
            # Combine all test cases input into one string
            if isinstance(input_data, list):
                input_str = format_c_input(input_data)
            else:
                input_str = str(input_data)

            with tempfile.TemporaryDirectory() as tmpdir:
                src = os.path.join(tmpdir, "code.c")
                exe = os.path.join(tmpdir, "run")

                # Ensure code is string
                if not isinstance(code, str):
                    return json.dumps({"error": f"C code must be string, got {type(code)}"})

                # Write full C program
                with open(src, "w", encoding="utf-8") as f:
                    f.write(code)

                # Compile
                compile_proc = subprocess.run(
                    ["gcc", src, "-o", exe],
                    capture_output=True,
                    text=True
                )
                if compile_proc.returncode != 0:
                    return json.dumps({"error": compile_proc.stderr.strip()})

                # Run compiled program with input
                run_proc = subprocess.run(
                    [exe],
                    input=input_str,
                    capture_output=True,
                    text=True,
                    timeout=5
                )
                if run_proc.returncode != 0:
                    return json.dumps({"error": run_proc.stderr.strip()})

                return run_proc.stdout.strip()

        # ---------- Run the code ----------
        run_proc = subprocess.run(
            cmd,
            input=input_data,
            capture_output=True,
            text=True,
            timeout=10,
            cwd=FIXED_PATH if language.lower() in ["java", "javascript"] else None
        )

        # ---------- Cleanup ----------
        if language.lower() in ["python", "c", "cpp"] and file_path and os.path.exists(file_path):
            os.unlink(file_path)
        if language.lower() in ["c", "cpp"] and 'exe_file' in locals() and os.path.exists(exe_file):
            os.unlink(exe_file)

        # ---------- Return output ----------
        if run_proc.returncode != 0:
            return json.dumps({"error": run_proc.stderr.strip()})
        return run_proc.stdout.strip()

    except subprocess.TimeoutExpired:
        return json.dumps({"error": "Execution timeout"})
    except Exception as e:
        import traceback
        print(traceback.format_exc())
        return json.dumps({"error": str(e)})

def get_extension(language: str) -> str:
    """Returns file extension for given language"""
    extensions = {
        "python": ".py",
        "javascript": ".js",
        "java": ".java",
        "cpp": ".cpp",
        "c": ".c"
    }
    return extensions.get(language.lower(), ".txt")








# import subprocess
# import tempfile
# import os
# import json
# import platform
# import requests

# FIXED_PATH = r"D:/DATA SCIENCE/Main/Technical_Screening_Bot"

# # ===================== JUDGE0 CONFIG =====================
# JUDGE0_URL = "http://localhost:2358"  # self-hosted Judge0
# LANGUAGE_MAP = {
#     "c": 50,
#     "java": 62
# }
# # ========================================================


# def run_judge0(language: str, code: str, stdin: str):
#     """
#     Executes C / Java code using Judge0
#     Returns None if Judge0 is unreachable (fallback trigger)
#     """
#     language_id = LANGUAGE_MAP.get(language.lower())
#     if not language_id:
#         return None

#     payload = {
#         "language_id": language_id,
#         "source_code": code,
#         "stdin": stdin
#     }

#     try:
#         res = requests.post(
#             f"{JUDGE0_URL}/submissions?wait=true",
#             json=payload,
#             timeout=15
#         )
#         result = res.json()

#         if result.get("compile_output"):
#             return json.dumps({"error": result["compile_output"]})

#         if result.get("stderr"):
#             return json.dumps({"error": result["stderr"]})

#         return (result.get("stdout") or "").strip()

#     except Exception:
#         return None  # Force fallback


# # ===================== MAIN EXECUTOR =====================
# def run_docker_sandbox(language: str, code, input_data: str) -> str:
#     print(f"\n🐳 EXECUTOR | Language={language}")

#     lang = language.lower()

#     # ================= LOCAL EXECUTION =================
#     try:
#         # ---------- PYTHON (LOCAL ONLY) ----------
#         if lang == "python":
#             with tempfile.NamedTemporaryFile(delete=False, suffix=".py", mode="w", encoding="utf-8") as f:
#                 f.write(code)
#                 file_path = f.name

#             run_proc = subprocess.run(
#                 ["python", file_path],
#                 input=input_data,
#                 capture_output=True,
#                 text=True,
#                 timeout=10
#             )
#             os.unlink(file_path)
#             return run_proc.stdout.strip()

#         # ---------- JAVA ----------
#         elif lang == "java":
#             os.makedirs(FIXED_PATH, exist_ok=True)

#             with open(os.path.join(FIXED_PATH, "Solution.java"), "w", encoding="utf-8") as f:
#                 f.write(code.get("solution", ""))

#             with open(os.path.join(FIXED_PATH, "Main.java"), "w", encoding="utf-8") as f:
#                 f.write(code.get("wrapper", ""))

#             compile_proc = subprocess.run(
#                 ["javac", "Solution.java", "Main.java"],
#                 cwd=FIXED_PATH,
#                 capture_output=True,
#                 text=True
#             )
#             if compile_proc.returncode != 0:
#                 raise Exception(compile_proc.stderr.strip())

#             run_proc = subprocess.run(
#                 ["java", "-cp", FIXED_PATH, "Main"],
#                 input=input_data,
#                 capture_output=True,
#                 text=True
#             )
#             if run_proc.returncode != 0:
#                 raise Exception(run_proc.stderr.strip())
#             return run_proc.stdout.strip()

#         # ---------- C ----------
#         elif lang == "c":
#             with tempfile.TemporaryDirectory() as tmpdir:
#                 source_path = os.path.join(tmpdir, "code.c")
#                 exe_path = os.path.join(
#                     tmpdir, "run.exe" if platform.system() == "Windows" else "run"
#                 )

#                 with open(source_path, "w", encoding="utf-8") as f:
#                     f.write(code.get("wrapper", ""))

#                 compile_cmd = ["gcc", source_path, "-o", exe_path]
#                 if platform.system() == "Windows":
#                     compile_cmd.append("-mconsole")

#                 compile_proc = subprocess.run(
#                     compile_cmd, capture_output=True, text=True
#                 )
#                 if compile_proc.returncode != 0:
#                     raise Exception(compile_proc.stderr.strip())

#                 run_proc = subprocess.run(
#                     [exe_path],
#                     input=input_data,
#                     capture_output=True,
#                     text=True,
#                     timeout=60
#                 )
#                 if run_proc.returncode != 0:
#                     raise Exception(run_proc.stderr.strip())

#                 return run_proc.stdout.strip()

#         else:
#             return json.dumps({"error": f"Unsupported language: {language}"})

#     except Exception as local_error:
#         # ================= FALLBACK TO JUDGE0 =================
#         if lang in ["java", "c"]:
#             print("⚠️ Local execution failed, falling back to Judge0...")
#             final_code = ""
#             if isinstance(code, dict):
#                 if lang == "java":
#                     final_code = code.get("solution", "") + "\n\n" + code.get("wrapper", "")
#                 elif lang == "c":
#                     final_code = code.get("wrapper", "")
#             judge0_output = run_judge0(lang, final_code, input_data)
#             if judge0_output is not None:
#                 return judge0_output

#         return json.dumps({"error": str(local_error)})




# import os
# import requests

# JUDGE0_URL = os.getenv("JUDGE0_URL", "http://35.237.163.219:2358")

# LANGUAGE_MAP = {
#     "c": 50,
#     "java": 62,
#     "python": 71
# }


# def build_source_code(language, code):
#     """
#     Converts wrapped code into a single source_code string
#     compatible with Judge0.
#     """

#     # Java wrapper style
#     if language == "java" and isinstance(code, dict):
#         return f"""
# import java.util.*;
# import java.lang.reflect.*;
# import java.util.concurrent.*;
    
# {code['solution']}

# {code['wrapper']}
# """

#     # Python wrapper already returns final string
#     if language == "python" and isinstance(code, str):
#         return code

#     # C → already full program
#     if language == "c" and isinstance(code, dict):
#         return f"""
# {code['solution']}

# {code['wrapper']}
# """

#     raise ValueError(f"Unsupported or invalid wrapped code for language: {language}")


# def run_judge0(source_code, language, stdin=""):
#     payload = {
#         "source_code": source_code,
#         "language_id": LANGUAGE_MAP[language],
#         "stdin": stdin
#     }

#     response = requests.post(
#         f"{JUDGE0_URL}/submissions?wait=true",
#         json=payload,
#         timeout=30
#     )

#     result = response.json()

#     # -------- SAFE OUTPUT HANDLING --------

#     if result.get("compile_output"):
#         return {
#             "status": "compile_error",
#             "output": result["compile_output"] or ""
#         }

#     if result.get("stderr"):
#         return {
#             "status": "runtime_error",
#             "output": result["stderr"] or ""
#         }

#     return {
#         "status": "success",
#         "output": result.get("stdout") or ""
#     }


# def run_executor(language, code, input_data=""):
#     final_code = build_source_code(language, code)
#     return run_judge0(final_code, language, input_data)
