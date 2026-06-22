# PromptOps Studio

PromptOps Studio is a developer environment and testing playground built to design, compile, evaluate, and refine prompt engineering templates and agentic workflows. The application provides tools to toggle prompting techniques, audit cost and latency metrics, validate output structures, and run self-correcting agent feedback loops.

## Core Features

### Template Preset Library
Includes standardized starter templates for security code audits, natural language to SQL translation, and structured entity summarization. Developers can add custom parameters and templates.

### Dynamic Variable Compiling
Converts prompt templates containing double curly brace placeholders into final compiled prompts by injecting user variables dynamically.

### Prompting Technique Injector
Exposes selectors to apply different prompting patterns:
- Zero-Shot Prompting
- Few-Shot Prompting (supported by a dynamic example list builder)
- Chain-of-Thought (injects reasoning directives)

### Structured Schema Validator
Allows developers to paste a JSON schema. The system validates the output of the model against the keys and data types specified in the schema.

### Automated Evaluation Scorecard
Grades responses in real-time based on structural validity, schema conformity, conversational fluff detection, and response text density. The dashboard displays an overall weighted score alongside latency and approximate token audits.

### Self-Correction Agent Loop
Runs a multi-step agent flow. If a validation error is detected, the agent compiles the traceback, appends it as system feedback, and prompts the model again to generate a corrected output.

## Architecture and Tech Stack

- Frontend: HTML5, CSS3, Vanilla JavaScript (asynchronous Fetch API). Styled with a professional light-blue and white theme.
- Backend: Python 3.10+, FastAPI (web framework), Uvicorn (ASGI server), Pydantic (data validation), Google Generative AI SDK, OpenAI SDK.

## Installation and Setup

### 1. Prerequisite
Ensure Python 3.10 or higher is installed on your system.

### 2. Set Up Virtual Environment
Open a terminal in the backend directory and run:
```bash
cd backend
python -m venv .venv
```

### 3. Install Dependencies
Activate the virtual environment and install the required libraries:
```bash
.venv\Scripts\pip install -r requirements.txt
```

### 4. Run the API Server
Start the Uvicorn server:
```bash
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 5. Launch the Dashboard
Open the frontend/index.html file directly in any web browser.

## Project Structure

```text
promptops-studio/
├── backend/
│   ├── app/
│   │   └── main.py             # FastAPI server application
│   ├── .venv/                  # Python virtual environment
│   └── requirements.txt        # Backend dependencies
├── frontend/
│   ├── index.html              # Dashboard layout
│   ├── styles.css              # Custom styling
│   └── app.js                  # Frontend state and API controllers
└── run.bat                     # Windows 1-click startup script
```

## How to Test the Project

### Simulation Mode (Offline)
1. Launch the backend server and open the frontend dashboard.
2. Leave the API Key field blank.
3. Select any template preset (e.g., Security & Code Reviewer).
4. Click Compile & Execute Prompt.
5. The application will return simulated outputs, latency statistics, and run the automated evaluator checkmarks.
6. Switch to the Self-Correction Agent Loop tab and click Run Self-Correction Agent to view a simulated multi-step correction sequence.

### Live API Mode
1. Enter your Gemini or OpenAI API Key in the top-right header input field.
2. Select a target model (e.g., Gemini 1.5 Flash).
3. Adjust variables or system prompts and click Compile & Execute.
4. The backend will send requests to the official model endpoint and evaluate live responses.
