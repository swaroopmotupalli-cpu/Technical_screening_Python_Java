import json
import os
import re
import ast
import asyncio
import inspect
from typing import List, Dict, Optional

# ---------------------- Extract function name (Python only) ----------------------
def extract_function_name(code: str) -> str:
    """Extract the first function name from Python code"""
    match = re.search(r'def\s+(\w+)\s*\(', code)
    return match.group(1) if match else 'solution'

# ---------------------- Code Wrapper ----------------------
def wrap_code(language, code):
    if language.lower() == "python":
        import textwrap
        code = textwrap.dedent(code)
        function_name = extract_function_name(code)

        return f"""{code}

import sys, json, ast, asyncio, inspect

sys.stdout.reconfigure(encoding='utf-8')

def parse_input(raw):
    try:
        return json.loads(raw)
    except:
        try:
            return ast.literal_eval(raw)
        except:
            return raw

try:
    raw_input = sys.stdin.read().strip()
    data = parse_input(raw_input)
    result = None

    func = None
    if '{function_name}' in globals():
        func = globals()['{function_name}']
    elif 'solution' in globals():
        func = globals()['solution']
    elif 'main' in globals():
        func = globals()['main']

    if not func:
        print(json.dumps({{"error": f"No valid function found. Define '{function_name}', 'solution', or 'main'"}}))
        sys.exit(0)

    if inspect.iscoroutinefunction(func):
        sig = inspect.signature(func)
        num_params = len(sig.parameters)

        if isinstance(data, dict):
            if num_params == 1:
                result = asyncio.run(func(data))
            else:
                result = asyncio.run(func(**data))
        elif isinstance(data, list):
            if num_params == 1:
                result = asyncio.run(func(data))
            else:
                result = asyncio.run(func(*data))
        else:
            result = asyncio.run(func(data))

    else:
        sig = inspect.signature(func)
        num_params = len(sig.parameters)

        if isinstance(data, dict):
            if num_params == 1:
                result = func(data)
            else:
                result = func(**data)
        elif isinstance(data, list):
            if num_params == 1:
                result = func(data)
            else:
                result = func(*data)
        else:
            result = func(data)

            
    # ---------------- Validation to prevent unhashable dict keys ----------------
    def validate(obj):
        if isinstance(obj, dict):
            for k in obj.keys():
                if isinstance(k, dict):
                    raise TypeError("Dictionary keys must be primitive types (str/int)")
                validate(obj[k])
        elif isinstance(obj, list):
            for i in obj:
                validate(i)
    validate(result)

    print(json.dumps(result, ensure_ascii=False, sort_keys=True))

except Exception as e:
    import traceback
    print(json.dumps({{"error": str(e), "traceback": traceback.format_exc()}}))
"""
# ---------------------- JAVA Wrapper ----------------------

    elif language.lower() == "java":

        JAVA_WRAPPER_CODE = r"""
        
import java.util.*;
import java.lang.reflect.*;
import java.util.concurrent.*;

    public class Main {

        private static final int TIME_LIMIT_SECONDS = 2;

        public static void main(String[] args) {
            try {
                //  Read full stdin
                Scanner sc = new Scanner(System.in);
                StringBuilder sb = new StringBuilder();
                while (sc.hasNextLine()) sb.append(sc.nextLine());
                sc.close();

                String inputStr = sb.toString().trim();
                if (inputStr.isEmpty()) {
                    System.out.print("null");
                    return;
                }

                Object parsedInput = Parser.parse(inputStr);

                //  Discover any static method with 1 parameter
                Method target = findTargetMethod();
                if (target == null) {
                    System.out.print("null");
                    return;
                }

                //  Type casting
                Class<?> paramType = target.getParameterTypes()[0];
                Object finalInput = TypeCaster.cast(parsedInput, paramType);

                //  Execute with timeout protection
                ExecutorService executor = Executors.newSingleThreadExecutor();
                Future<Object> future = executor.submit(() -> target.invoke(null, finalInput));

                Object result;
                try {
                    result = future.get(TIME_LIMIT_SECONDS, TimeUnit.SECONDS);
                } catch (TimeoutException e) {
                    System.out.print("null");
                    executor.shutdownNow();
                    return;
                }

                executor.shutdownNow();

                //  Output (strict JSON)
                System.out.print(JsonUtil.toJson(result).trim());

            } catch (Exception e) {
                System.out.print("null");
            }
        }

        private static Method findTargetMethod() {
            try {
                Class<?> sol = Class.forName("Solution");
                for (Method m : sol.getDeclaredMethods()) {
                    if (Modifier.isStatic(m.getModifiers()) && m.getParameterCount() == 1) {
                        m.setAccessible(true);
                        return m;
                    }
                }
            } catch (ClassNotFoundException ignored) {}
            return null;
        }
    }

    /* ================= TYPE CASTER ================= */

    class TypeCaster {
        static Object cast(Object input, Class<?> type) {
            if (input == null) return null;
            if (type.isInstance(input)) return input;

            if (type == int.class || type == Integer.class)
                return ((Number) input).intValue();

            if (type == long.class || type == Long.class)
                return ((Number) input).longValue();

            if (type == double.class || type == Double.class)
                return ((Number) input).doubleValue();

            if (type == boolean.class || type == Boolean.class)
                return input;

            return input;
        }
    }

    /* ================= JSON PARSER ================= */

    class Parser {

        public static Object parse(String s) {
            s = s.trim();
            if (s.isEmpty()) return null;
            if (s.startsWith("[")) return parseList(s);
            if (s.startsWith("{")) return parseMap(s);
            if (s.startsWith("\"")) return s.substring(1, s.length() - 1);
            if (s.equals("true")) return true;
            if (s.equals("false")) return false;
            if (s.matches("-?\\d+")) return Integer.parseInt(s);
            if (s.matches("-?\\d+\\.\\d+")) return Double.parseDouble(s);
            return s;
        }

        static List<Object> parseList(String s) {
            List<Object> list = new ArrayList<>();
            s = s.substring(1, s.length() - 1).trim();
            if (s.isEmpty()) return list;

            int depth = 0;
            boolean inString = false;
            StringBuilder cur = new StringBuilder();
            char prev = 0;

            for (char c : s.toCharArray()) {
                if (c == '"' && prev != '\\') inString = !inString;
                if (!inString) {
                    if (c == '[' || c == '{') depth++;
                    if (c == ']' || c == '}') depth--;
                }
                if (c == ',' && depth == 0 && !inString) {
                    list.add(parse(cur.toString().trim()));
                    cur.setLength(0);
                } else {
                    cur.append(c);
                }
                prev = c;
            }
            if (cur.length() > 0) list.add(parse(cur.toString().trim()));
            return list;
        }

        static Map<String, Object> parseMap(String s) {
            Map<String, Object> map = new LinkedHashMap<>();
            s = s.substring(1, s.length() - 1).trim();
            if (s.isEmpty()) return map;

            int depth = 0;
            boolean inString = false;
            StringBuilder key = new StringBuilder();
            StringBuilder val = new StringBuilder();
            boolean readingKey = true;
            char prev = 0;

            for (char c : s.toCharArray()) {
                if (c == '"' && prev != '\\') inString = !inString;

                if (!inString) {
                    if (c == '{' || c == '[') depth++;
                    if (c == '}' || c == ']') depth--;
                }

                if (c == ':' && depth == 0 && readingKey && !inString) {
                    readingKey = false;
                    continue;
                }

                if (c == ',' && depth == 0 && !readingKey && !inString) {
                    map.put(clean(key), parse(val.toString().trim()));
                    key.setLength(0);
                    val.setLength(0);
                    readingKey = true;
                    continue;
                }

                if (readingKey) key.append(c);
                else val.append(c);

                prev = c;
            }

            if (key.length() > 0)
                map.put(clean(key), parse(val.toString().trim()));

            return map;
        }

        static String clean(StringBuilder sb) {
            return sb.toString().trim().replace("\"", "");
        }
    }

    /* ================= JSON SERIALIZER ================= */

    class JsonUtil {

        public static String toJson(Object obj) {
            if (obj == null) return "null";
            if (obj instanceof String) return "\"" + escape((String) obj) + "\"";
            if (obj instanceof Number || obj instanceof Boolean) return obj.toString();

            if (obj instanceof Map) {
                StringBuilder sb = new StringBuilder("{");
                boolean first = true;
                for (Map.Entry<?, ?> e : ((Map<?, ?>) obj).entrySet()) {
                    if (!first) sb.append(",");
                    first = false;
                    sb.append("\"").append(escape(String.valueOf(e.getKey()))).append("\":");
                    sb.append(toJson(e.getValue()));
                }
                return sb.append("}").toString();
            }

            if (obj instanceof List) {
                StringBuilder sb = new StringBuilder("[");
                boolean first = true;
                for (Object o : (List<?>) obj) {
                    if (!first) sb.append(",");
                    first = false;
                    sb.append(toJson(o));
                }
                return sb.append("]").toString();
            }

            return "\"" + escape(obj.toString()) + "\"";
        }

        static String escape(String s) {
            return s.replace("\\", "\\\\").replace("\"", "\\\"");
        }
    }

    """

        return {
            "solution": code,   # candidate writes ONLY Solution.solve(...)
            "wrapper": JAVA_WRAPPER_CODE
        }





# ---------------- C wrapper ----------------
    elif language.lower() == "c":
        return code



    else:
        return {"solution": code, "wrapper": ""}

    # ---------------- DEFAULT ----------------
    # else: return {"solution": code, "wrapper":""}

# ---------------------- Normalizer ----------------------
def normalize(value):
    if isinstance(value, str):
        value = value.replace('null', 'None') \
                     .replace('true', 'True') \
                     .replace('false', 'False')
        value = re.sub(r'([{,]\s*)([a-zA-Z_]\w*)(\s*:)', r'\1"\2"\3', value)
        value = re.sub(r'^JSON\.stringify\((.*)\)$', r'\1', value)
        try:
            return json.loads(value)
        except:
            try:
                return ast.literal_eval(value)
            except:
                return value
    elif isinstance(value, dict):
        # Convert dict keys to string to prevent unhashable errors
        return {str(k): normalize(v) for k, v in value.items()}
    elif isinstance(value, list):
        return [normalize(v) for v in value]
    return value

# ---------------------- JAVA Input Formatter (SAFE EXTENSION) ----------------------

def format_java_input(parsed_input):
    """
    Convert parsed JSON into Java-friendly format.
    For executor, we pass JSON string as-is, Java will parse it into List<Map<String, Object>>
    """
    import json
    return json.dumps(parsed_input)

# ---------------------- C Input Formatter (SAFE EXTENSION) ----------------------
def format_c_input(parsed_input, schema=None):
    """
    Convert JSON input into C-friendly stdin text.

    schema (optional):
    {
        "type": "list",
        "count": true,
        "fields": ["serverId", "serviceName", "status"]
    }
    """

    lines = []

    # ---------- LIST ----------
    if isinstance(parsed_input, list):
        lines.append(str(len(parsed_input)))

        for item in parsed_input:
            # list of dicts
            if isinstance(item, dict):
                if schema and "fields" in schema:
                    # SAFE, schema-driven order
                    row = [str(item[field]) for field in schema["fields"]]
                else:
                    # fallback (not recommended, but generic)
                    row = [str(v) for v in item.values()]
                lines.append(" ".join(row))

            # list of primitives
            else:
                lines.append(str(item))

        return "\n".join(lines)

    # ---------- DICT ----------
    elif isinstance(parsed_input, dict):
        for key, value in parsed_input.items():

            if isinstance(value, list):
                lines.append(str(len(value)))

                for item in value:

                    # dict items
                    if isinstance(item, dict):
                        if schema and "fields" in schema:
                            row = [str(item[field]) for field in schema["fields"]]
                        else:
                            row = [str(v) for v in item.values()]
                        lines.append(" ".join(row))

                    # list items (THIS WAS MISSING)
                    elif isinstance(item, list):
                        row = [str(v) for v in item]
                        lines.append(" ".join(row))

                    # primitive items
                    else:
                        lines.append(str(item))

            else:
                lines.append(str(value))


    # ---------- PRIMITIVE ----------
    else:
        return str(parsed_input)



# ---------------------- Main Runner ----------------------
def run_in_sandbox(
    language: str,
    code: str,
    questionId: Optional[str] = None,
    test_cases: Optional[List[Dict]] = None
) -> List[Dict]:
    from executor import run_docker_sandbox
    # from executor import run_executor

    # Load test cases if not provided
    if test_cases is None:
        if questionId is None:
            raise ValueError("Either test_cases or questionId must be provided")

        problem_path = os.path.join(
            os.path.dirname(__file__),
            "testcases",
            f"{questionId}.json"
        )

        if not os.path.exists(problem_path):
            raise FileNotFoundError(f"Test case file not found: {problem_path}")

        with open(problem_path, "r", encoding="utf-8") as f:
            problem = json.load(f)

        test_cases = problem.get("testcases", [])

    results = []

    for tc in test_cases:
        parsed_input = normalize(tc["input"])
        
        # if language.lower() in ("java", "python", "c"):
        #     input_str = json.dumps(parsed_input)

        
        if language.lower() == "python":
            input_str = str(parsed_input)
        elif language.lower() == "c":
            input_str = format_c_input(parsed_input)
            # input_str = json.dumps(parsed_input, separators=(',', ':'))
            
        #     if isinstance(parsed_input, list):
        #         input_str = " ".join(str(x) for x in parsed_input)
        #     elif isinstance(parsed_input, dict):
        #         input_str = " ".join(str(v) for v in parsed_input.values())
        #     else:
        #         input_str = str(parsed_input)
        # elif language.lower() == "c":
        #     if isinstance(parsed_input, list):
        #         lines = [str(len(parsed_input))]
        #         for item in parsed_input:
        #             if isinstance(item, dict):
        #                 # flatten dict values
        #                 line = " ".join(str(v) for v in item.values())
        #                 lines.append(line)
        #             else:
        #                 lines.append(str(item))
        #         input_str = "\n".join(lines)
        #     elif isinstance(parsed_input, dict):
        #         lines = ["1"]
        #         line = " ".join(str(v) for v in parsed_input.values())
        #         lines.append(line)
        #         input_str = "\n".join(lines)
        #     else:
        #         input_str = str(parsed_input)    
            

            
            # if isinstance(parsed_input, list):
            #     n = len(parsed_input)
            #     lines = [str(n)]
            #     for item in parsed_input:
            #         if isinstance(item, dict):
            #     # Join all values in order, converting each to string
            #             line = " ".join(str(v) for v in item.values())
            #             lines.append(line)
            #         else:
            #             lines.append(str(item))
            #     input_str = "\n".join(lines)
            # else:
            #     input_str = ""
        
        elif language.lower() == "java":
            input_str = format_java_input(parsed_input)
        else:
            input_str = str(parsed_input)
        
        
        
        
        
        # parsed_input = normalize(tc["input"])
        # if language.lower() == "python":
        #     input_str = str(parsed_input) 
        # else:
        #     input_str = json.dumps(parsed_input)
        
        
        #-------- Reference------#

#         if isinstance(parsed_input, str):
#             input_str = parsed_input
#         elif parsed_input is not None:
#             input_str = str(parsed_input)
#         else:
#             with open("output.json", "w") as f:
#                 json.dump(parsed_input, f)
 
        # parsed_input = normalize(tc["input"])
        # input_str = parsed_input if isinstance(parsed_input, str) else str(parsed_input)
            #---------------------------#
            
        # Wrap code
        # wrapped = wrap_code(language, code)

        # -------- JAVA PATH --------
        # if language.lower() == "java":
        #     wrapped = wrap_code(language, code)

    # Combine Solution + Main into ONE STRING
            # combined_code = {
            #     "solution": wrapped["solution"],
            #     "wrapper": wrapped["wrapper"]
            # }

        # if language.lower() == "c":
        #     wrapped = code          # MUST be str
        # else:
        wrapped = wrap_code(language, code)
        
        # output = run_executor(
        #         language=language,
        #         code=wrapped,     #  executor already expects this
        #         input_data=input_str
        #     )
        
        output = run_docker_sandbox(
                language=language,
                code=wrapped,     #  executor already expects this
                input_data=input_str
            )
        
        
        # -------- OTHER LANGUAGES (PYTHON) --------
        # else:
        #     wrapped_code = wrap_code(language, code)
        #     output = run_docker_sandbox(
        #         language=language,
        #         code=wrapped_code,                 # ✅ STRING
        #         input_data=input_str
        #     )

        if isinstance(output, dict):
            if output.get("status") != "success":
                actual = output.get("output", "")
            else:
                actual = output.get("output", "")
        else:
            actual =output        


        actual = normalize(actual)

        
        expected = normalize(tc.get("output", tc.get("expected", "")))
        # actual = normalize(output.strip())

        results.append({
            "input": parsed_input,
            "expected": expected,
            "actual": actual,
            "passed": actual == expected
        })

    return results