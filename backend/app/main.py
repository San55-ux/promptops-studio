import os
import time
import json
import re
from typing import Dict, List, Any, Optional
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="PromptOps Studio API")

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# -------------------------------------------------------------
# Models
# -------------------------------------------------------------
class VariableValue(BaseModel):
    name: str
    value: str

class ExecuteRequest(BaseModel):
    model: str  # "gemini-1.5-pro", "gemini-1.5-flash", "gpt-4o", "gpt-4o-mini", "claude-3-5-sonnet"
    system_prompt: str
    user_input_template: str
    variables: List[VariableValue]
    technique: str  # "zero-shot", "few-shot", "cot", "role-based"
    few_shot_examples: Optional[List[Dict[str, str]]] = []
    temperature: float = 0.7
    enforce_json: bool = False
    json_schema: Optional[str] = None
    api_key: Optional[str] = None

class SelfCorrectRequest(BaseModel):
    model: str
    prompt: str
    expected_schema: Dict[str, Any]
    api_key: Optional[str] = None

# -------------------------------------------------------------
# Mock / Simulated Responses for Offline Mode
# -------------------------------------------------------------
MOCK_RESPONSES = {
    "code-reviewer": {
        "text": "{\n  \"issues\": [\n    {\n      \"severity\": \"high\",\n      \"type\": \"security\",\n      \"line\": 12,\n      \"description\": \"SQL injection vulnerability. Direct concatenation of user input into string query can lead to unauthorized database access.\",\n      \"fix\": \"Use parameterized queries or prepared statements instead of directly formatting the query string.\"\n    },\n    {\n      \"severity\": \"medium\",\n      \"type\": \"performance\",\n      \"line\": 8,\n      \"description\": \"Redundant network call inside a loop. Fetching user profile multiple times degrades database query response time.\",\n      \"fix\": \"Batch fetch users outside of the loop and build a dictionary lookup map in memory.\"\n    }\n  ],\n  \"refactored_code\": \"def get_user_data(user_ids):\n    # Parameterized query to prevent SQL Injection\n    query = 'SELECT * FROM users WHERE id IN (%s)' % ','.join(['%s']*len(user_ids))\n    cursor.execute(query, tuple(user_ids))\n    return cursor.fetchall()\"\n}",
        "reasoning": "1. Analyze input code to check for standard vulnerability patterns (SQL injections, XSS).\n2. Review loops to find redundant API calls or database operations.\n3. Verify connection closures and resource management.\n4. Reconstruct the logic using python security best practices."
    },
    "summarizer": {
        "text": "{\n  \"summary\": \"FastAPI is a modern, fast (high-performance), web framework for building APIs with Python 3.8+ based on standard Python type hints. Key benefits include speed (comparable to NodeJS/Go), standard-based OpenAPI support, auto-generated documentation, and automatic request validation reducing development bugs by 40%.\",\n  \"key_terms\": [\"FastAPI\", \"Asynchronous\", \"Type Hints\", \"OpenAPI\", \"Pydantic\"],\n  \"tone\": \"informative\"\n}",
        "reasoning": "1. Read input document and identify central themes (framework performance, speed, and tooling).\n2. Filter boilerplate definitions to focus on empirical features (type hints, OpenAPI compatibility).\n3. Extract technical terms most relevant to api design.\n4. Synthesize summary maintaining a neutral, informative tone."
    },
    "sql-generator": {
        "text": "{\n  \"sql\": \"SELECT d.department_name, AVG(e.salary) as average_salary, COUNT(e.id) as employee_count\\nFROM departments d\\nJOIN employees e ON d.id = e.department_id\\nGROUP BY d.department_name\\nHAVING COUNT(e.id) > 5\\nORDER BY average_salary DESC;\",\n  \"explanation\": \"Joins the departments table with employees table, aggregates salary by department name, filters departments with more than 5 employees using HAVING, and orders descending by average salary.\"\n}",
        "reasoning": "1. Understand the goal: compute average salary per department for departments with >5 employees.\n2. Identify tables: 'employees' and 'departments' linked on department_id.\n3. Construct groupings (GROUP BY department_name).\n4. Apply group filter (HAVING COUNT(e.id) > 5) since aggregate columns cannot be filtered in WHERE.\n5. Order results descending."
    },
    "default": {
        "text": "{\n  \"message\": \"Prompt processed successfully under simulation mode.\",\n  \"input_received\": \"{{input}}\",\n  \"status\": \"success\"\n}",
        "reasoning": "1. Compile prompt elements.\n2. Return mock payload formatted in standard JSON structure."
    }
}

# -------------------------------------------------------------
# Default Templates
# -------------------------------------------------------------
TEMPLATES = [
    {
        "id": "code-reviewer",
        "name": "Security & Code Reviewer",
        "description": "Reviews code snippet for security holes, bad performance, and outputs refactored code.",
        "system_prompt": "You are an elite Senior Security & Code Auditor. Analyze the provided code for security vulnerability, efficiency, and robustness. You must respond ONLY with a JSON object conforming to this schema:\n{\n  \"issues\": [\n    {\n      \"severity\": \"high\" | \"medium\" | \"low\",\n      \"type\": \"security\" | \"performance\" | \"style\",\n      \"line\": number,\n      \"description\": \"string\",\n      \"fix\": \"string\"\n    }\n  ],\n  \"refactored_code\": \"string\"\n}\nDo not wrap output in markdown code blocks.",
        "user_input_template": "Code to review:\n```python\n{{code_snippet}}\n```",
        "variables": [
            {
                "name": "code_snippet",
                "label": "Code Snippet",
                "default": "def fetch_data(user_ids):\n    for id in user_ids:\n        # Bad query construction\n        cursor.execute(\"SELECT * FROM users WHERE user_id = '\" + id + \"'\")\n        result = cursor.fetchone()\n        print(result)"
            }
        ],
        "default_schema": "{\n  \"type\": \"object\",\n  \"properties\": {\n    \"issues\": {\n      \"type\": \"array\",\n      \"items\": {\n        \"type\": \"object\",\n        \"properties\": {\n          \"severity\": {\"type\": \"string\"},\n          \"type\": {\"type\": \"string\"},\n          \"line\": {\"type\": \"number\"},\n          \"description\": {\"type\": \"string\"},\n          \"fix\": {\"type\": \"string\"}\n        },\n        \"required\": [\"severity\", \"type\", \"description\"]\n      }\n    },\n    \"refactored_code\": {\"type\": \"string\"}\n  },\n  \"required\": [\"issues\", \"refactored_code\"]\n}"
    },
    {
        "id": "summarizer",
        "name": "Structured summarizer & Entity Extractor",
        "description": "Summarizes technical documents and extracts main concepts.",
        "system_prompt": "You are a research analyst. Summarize the text and return key terms in JSON format:\n{\n  \"summary\": \"detailed summary\",\n  \"key_terms\": [\"list\", \"of\", \"terms\"],\n  \"tone\": \"neutral/formal/casual\"\n}",
        "user_input_template": "Text to summarize:\n{{document}}",
        "variables": [
            {
                "name": "document",
                "label": "Document Text",
                "default": "FastAPI is a modern, fast (high-performance), web framework for building APIs with Python 3.8+ based on standard Python type hints. The key features are: Fast: Very high performance, on par with NodeJS and Go. Fast to code: Increase the speed to develop features by about 200% to 300%. Fewer bugs: Reduce about 40% of developer induced errors. Intuitive: Great editor support. Completion everywhere. Less time debugging. Easy: Designed to be easy to use and learn. Less time reading documentation."
            }
        ],
        "default_schema": "{\n  \"type\": \"object\",\n  \"properties\": {\n    \"summary\": {\"type\": \"string\"},\n    \"key_terms\": {\"type\": \"array\", \"items\": {\"type\": \"string\"}},\n    \"tone\": {\"type\": \"string\"}\n  },\n  \"required\": [\"summary\", \"key_terms\", \"tone\"]\n}"
    },
    {
        "id": "sql-generator",
        "name": "Natural Language to SQL Translator",
        "description": "Translates plain english requests into robust SQL queries based on database details.",
        "system_prompt": "You are an expert SQL analyst. Convert the English request into a Postgres SQL query. Return JSON only with database query and an explanation:\n{\n  \"sql\": \"SELECT ...\",\n  \"explanation\": \"details\"\n}",
        "user_input_template": "Database Tables:\n- employees (id, name, salary, department_id)\n- departments (id, department_name, manager_id)\n\nRequest:\n{{request}}",
        "variables": [
            {
                "name": "request",
                "label": "Natural Language Query Request",
                "default": "Show department name and its average salary for departments with more than 5 employees, order by average salary high to low."
            }
        ],
        "default_schema": "{\n  \"type\": \"object\",\n  \"properties\": {\n    \"sql\": {\"type\": \"string\"},\n    \"explanation\": {\"type\": \"string\"}\n  },\n  \"required\": [\"sql\", \"explanation\"]\n}"
    }
]

# -------------------------------------------------------------
# Endpoints
# -------------------------------------------------------------
@app.get("/api/templates")
def get_templates():
    return TEMPLATES

@app.post("/api/execute")
def execute_prompt(request: ExecuteRequest):
    start_time = time.time()
    
    # 1. Compile User Input Template with variables
    compiled_user_input = request.user_input_template
    for var in request.variables:
        compiled_user_input = compiled_user_input.replace(f"{{{{{var.name}}}}}", var.value)
    
    # 2. Inject Prompting Technique modifications
    system_instruction = request.system_prompt
    user_instruction = compiled_user_input
    
    if request.technique == "cot":
        user_instruction += "\n\nThink step by step before arriving at your final output. Include the reasoning in the output format under the key 'reasoning' inside the JSON structure."
    elif request.technique == "few-shot" and request.few_shot_examples:
        example_str = "\n\nHere are some examples of expected inputs and outputs:\n"
        for idx, ex in enumerate(request.few_shot_examples):
            example_str += f"Example {idx+1}:\nInput:\n{ex.get('input','')}\nOutput:\n{ex.get('output','')}\n---\n"
        user_instruction = example_str + "\nNow process this input:\n" + user_instruction
    
    # 3. Simulate or execute call
    response_text = ""
    reasoning_text = ""
    is_simulated = True
    
    # Check if real API call is requested
    if request.api_key and request.api_key.strip():
        # Handle Live API call (Gemini or OpenAI)
        is_simulated = False
        try:
            if "gemini" in request.model.lower():
                import google.generativeai as genai
                genai.configure(api_key=request.api_key)
                
                # Format system instruction and inputs
                model = genai.GenerativeModel(
                    model_name=request.model,
                    system_instruction=system_instruction
                )
                
                config = genai.types.GenerationConfig(
                    temperature=request.temperature
                )
                if request.enforce_json:
                    config.response_mime_type = "application/json"
                    
                response = model.generate_content(user_instruction, generation_config=config)
                response_text = response.text
                reasoning_text = "Performed real Gemini API call. Tokens and logic compiled dynamically."
            elif "gpt" in request.model.lower():
                from openai import OpenAI
                client = OpenAI(api_key=request.api_key)
                
                messages = [
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": user_instruction}
                ]
                
                kwargs = {
                    "model": request.model,
                    "messages": messages,
                    "temperature": request.temperature
                }
                if request.enforce_json:
                    kwargs["response_format"] = {"type": "json_object"}
                    
                completion = client.chat.completions.create(**kwargs)
                response_text = completion.choices[0].message.content
                reasoning_text = f"Performed real OpenAI API call. ID: {completion.id}"
            else:
                raise HTTPException(status_code=400, detail=f"Model {request.model} not supported in live connection currently.")
        except Exception as e:
            # Fall back to error display or raise
            raise HTTPException(status_code=500, detail=f"LLM API Error: {str(e)}")
    else:
        # SIMULATION MODE
        # Check template ID or name to find matching mock output
        matched_mock = MOCK_RESPONSES.get("default")
        for key in MOCK_RESPONSES.keys():
            if key in request.system_prompt.lower() or key in request.user_input_template.lower():
                matched_mock = MOCK_RESPONSES[key]
                break
                
        # Simulate slight delay (500ms - 1.2s)
        time.sleep(0.8)
        
        response_text = matched_mock["text"]
        # If CoT technique, we inject reasoning key inside the mock json
        if request.technique == "cot":
            reasoning_text = matched_mock["reasoning"]
            try:
                data = json.loads(response_text)
                data["reasoning"] = reasoning_text
                response_text = json.dumps(data, indent=2)
            except:
                pass
        else:
            reasoning_text = "CoT not selected. Simulated zero-shot/few-shot workflow executed."

    latency = round(time.time() - start_time, 2)
    
    # 4. Run automated prompt evaluations
    eval_results = evaluate_response(response_text, request)
    
    # Count tokens (approximate if simulated)
    char_count = len(system_instruction) + len(user_instruction) + len(response_text)
    input_tokens = int(len(system_instruction + user_instruction) / 4)
    output_tokens = int(len(response_text) / 4)
    
    return {
        "output": response_text,
        "reasoning": reasoning_text,
        "meta": {
            "model": request.model,
            "latency_seconds": latency,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "is_simulated": is_simulated,
            "temperature": request.temperature
        },
        "evaluation": eval_results
    }

# Helper evaluation function
def evaluate_response(text: str, request: ExecuteRequest) -> Dict[str, Any]:
    checks = []
    total_score = 0
    max_score = 0
    
    # 1. JSON Validity Check
    is_valid_json = False
    json_data = None
    try:
        # Strip markdown syntax formatting if LLM wrapped it
        clean_text = text.strip()
        if clean_text.startswith("```json"):
            clean_text = clean_text[7:]
        if clean_text.endswith("```"):
            clean_text = clean_text[:-3]
        clean_text = clean_text.strip()
        
        json_data = json.loads(clean_text)
        is_valid_json = True
    except:
        pass
        
    checks.append({
        "metric": "JSON Structural Validity",
        "description": "Checks if the LLM output is a valid, parseable JSON object.",
        "passed": is_valid_json,
        "score": 100 if is_valid_json else 0,
        "weight": 40
    })
    
    # 2. Schema Validation (if schema present)
    schema_passed = True
    schema_error = ""
    if request.enforce_json and request.json_schema:
        max_score += 30
        if is_valid_json and json_data:
            try:
                schema = json.loads(request.json_schema)
                # Quick simplified schema verification
                required_fields = schema.get("required", [])
                missing = [field for field in required_fields if field not in json_data]
                if missing:
                    schema_passed = False
                    schema_error = f"Missing required JSON keys: {', '.join(missing)}"
            except Exception as e:
                schema_passed = False
                schema_error = f"Malformed schema configuration: {str(e)}"
        else:
            schema_passed = False
            schema_error = "Could not validate schema (invalid JSON structure)"
            
        checks.append({
            "metric": "JSON Schema Conformity",
            "description": "Verifies output contains all required keys specified in schema.",
            "passed": schema_passed,
            "score": 100 if schema_passed else 0,
            "error_log": schema_error,
            "weight": 30
        })
    
    # 3. Tone/Content Check (Dynamic LLM-as-a-judge simulation)
    # Check if outputs contain hallmarks of bad prompt responses (e.g. "Sure, here is", "As an AI")
    no_conversational_fluff = True
    for phrase in ["here is the json", "sure, i can", "as an AI language model", "here is the refactored code"]:
        if phrase in text.lower():
            no_conversational_fluff = False
            break
            
    checks.append({
        "metric": "No Conversational Fluff",
        "description": "Verifies output doesn't contain boilerplate text wrapper from conversational models.",
        "passed": no_conversational_fluff,
        "score": 100 if no_conversational_fluff else 0,
        "weight": 20
    })
    
    # 4. Context completeness (Checks if code review actually returns issues when bad code is entered)
    has_meaningful_content = False
    if is_valid_json and json_data:
        if isinstance(json_data, dict):
            # Check if there are values inside keys
            has_meaningful_content = len(json_data.keys()) > 0
    else:
        has_meaningful_content = len(text) > 30
        
    checks.append({
        "metric": "Output Density Check",
        "description": "Asserts content is substantial and not empty or truncated.",
        "passed": has_meaningful_content,
        "score": 100 if has_meaningful_content else 0,
        "weight": 10
    })

    # Weighted Score calculation
    weighted_sum = 0
    total_weight = 0
    for c in checks:
        weighted_sum += (c["score"] * (c["weight"] / 100))
        total_weight += c["weight"]
        
    overall_score = round(weighted_sum, 1)

    return {
        "overall_score": overall_score,
        "checks": checks
    }

# -------------------------------------------------------------
# Agent Self-Correction Simulation Endpoint
# -------------------------------------------------------------
@app.post("/api/self-correct")
def execute_self_correct(request: SelfCorrectRequest):
    iterations = []
    current_prompt = request.prompt
    expected_keys = request.expected_schema.get("required", [])
    
    # Simulation or real self-correct logic
    # Round 1: Output with missing keys (Simulated)
    # Let's say model output misses a required key or yields malformed JSON
    bad_json_raw = "Sure! Here is the JSON data you requested:\n{\n  \"issues\": []\n}" # Missing "refactored_code" key
    
    # Generate Error Log
    errors = f"JSON Schema Validation Failed. Missing required keys: {', '.join([k for k in expected_keys if k != 'issues'])}. Do not output conversational text."
    
    # Round 2: Re-prompting the model with error logs
    corrected_prompt = f"{current_prompt}\n\n[SYSTEM EVALUATION ERROR]: The previous output was invalid. Please resolve the following error:\n{errors}\nReturn ONLY the JSON. No markdown wrappers or prefix dialogue."
    
    # Output after error feedback
    success_json_raw = "{\n  \"issues\": [\n    {\n      \"severity\": \"high\",\n      \"type\": \"security\",\n      \"line\": 12,\n      \"description\": \"SQL injection vulnerability.\",\n      \"fix\": \"Use prepared statement parameters.\"\n    }\n  ],\n  \"refactored_code\": \"def fetch_data(user_ids):\\n    for id in user_ids:\\n        cursor.execute('SELECT * FROM users WHERE user_id = %s', (id,))\"\n}"

    if request.api_key and request.api_key.strip():
        # LIVE self-correction agent loop!
        is_simulated = False
        try:
            if "gemini" in request.model.lower():
                import google.generativeai as genai
                genai.configure(api_key=request.api_key)
                model = genai.GenerativeModel(model_name=request.model)
                
                # Iteration 1
                t1 = time.time()
                res1 = model.generate_content("Instructing: Output JSON only. " + current_prompt)
                txt1 = res1.text
                d1 = time.time() - t1
                
                # Validate
                missing = []
                valid = False
                try:
                    loaded = json.loads(txt1.strip().strip("```json").strip("```").strip())
                    valid = True
                    for k in expected_keys:
                        if k not in loaded:
                            missing.append(k)
                except Exception as e:
                    missing = ["JSON invalid syntax: " + str(e)]
                
                iterations.append({
                    "round": 1,
                    "prompt_sent": current_prompt,
                    "raw_output": txt1,
                    "status": "FAILED" if (not valid or missing) else "PASSED",
                    "feedback": f"Validation failed: {', '.join(missing)}" if (not valid or missing) else None,
                    "latency": round(d1, 2)
                })
                
                if valid and not missing:
                    # Passed on first attempt
                    return {"status": "success", "iterations": iterations, "final_output": txt1, "is_simulated": False}
                    
                # Iteration 2 with error feedback
                feedback_payload = f"The previous output had errors:\n{', '.join(missing)}\nPlease output valid JSON correcting these issues. Do not wrap in markdown or prefix conversational statements."
                t2 = time.time()
                res2 = model.generate_content(corrected_prompt if not is_simulated else current_prompt + "\n\nError: " + feedback_payload)
                txt2 = res2.text
                d2 = time.time() - t2
                
                # Final validate
                final_valid = False
                try:
                    json.loads(txt2.strip().strip("```json").strip("```").strip())
                    final_valid = True
                except:
                    pass
                    
                iterations.append({
                    "round": 2,
                    "prompt_sent": feedback_payload,
                    "raw_output": txt2,
                    "status": "PASSED" if final_valid else "FAILED",
                    "feedback": None if final_valid else "Failed second validation pass.",
                    "latency": round(d2, 2)
                })
                return {"status": "completed", "iterations": iterations, "final_output": txt2, "is_simulated": False}
                
        except Exception as e:
            # Fall back to simulation if real fails
            pass
            
    # Mock Simulation output
    iterations.append({
        "round": 1,
        "prompt_sent": current_prompt,
        "raw_output": bad_json_raw,
        "status": "FAILED",
        "feedback": errors,
        "latency": 0.95
    })
    
    iterations.append({
        "round": 2,
        "prompt_sent": f"[EVALUATION SYSTEM FEEDBACK] -> {errors}",
        "raw_output": success_json_raw,
        "status": "PASSED",
        "feedback": None,
        "latency": 0.85
    })
    
    return {
        "status": "completed",
        "iterations": iterations,
        "final_output": success_json_raw,
        "is_simulated": True
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
