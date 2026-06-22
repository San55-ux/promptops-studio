// Constants & Configuration
const BACKEND_URL = 'http://127.0.0.1:8000';
let templatesList = [];
let activeTemplate = null;
let fewShotExamples = [];

// DOM Elements
const apiKeyInput = document.getElementById('apiKeyInput');
const modeBadge = document.getElementById('modeBadge');
const templateSelector = document.getElementById('templateSelector');
const modelSelector = document.getElementById('modelSelector');
const temperatureRange = document.getElementById('temperatureRange');
const tempVal = document.getElementById('tempVal');
const techniqueSelector = document.getElementById('techniqueSelector');
const variablesContainer = document.getElementById('variablesContainer');
const enforceJsonCheckbox = document.getElementById('enforceJsonCheckbox');
const schemaEditorContainer = document.getElementById('schemaEditorContainer');
const schemaTextArea = document.getElementById('schemaTextArea');

const playgroundTabBtn = document.getElementById('playgroundTabBtn');
const selfCorrectTabBtn = document.getElementById('selfCorrectTabBtn');
const playgroundTab = document.getElementById('playgroundTab');
const selfCorrectTab = document.getElementById('selfCorrectTab');

const systemPromptArea = document.getElementById('systemPromptArea');
const userInputTemplateArea = document.getElementById('userInputTemplateArea');
const fewShotSetupContainer = document.getElementById('fewShotSetupContainer');
const fewShotExamplesList = document.getElementById('fewShotExamplesList');
const addExampleBtn = document.getElementById('addExampleBtn');

const runPromptBtn = document.getElementById('runPromptBtn');
const runSelfCorrectBtn = document.getElementById('runSelfCorrectBtn');
const copyOutputBtn = document.getElementById('copyOutputBtn');

const outputPre = document.getElementById('outputPre');
const metaLatency = document.getElementById('metaLatency');
const metaInputTokens = document.getElementById('metaInputTokens');
const metaOutputTokens = document.getElementById('metaOutputTokens');
const metaScore = document.getElementById('metaScore');

const scoreBarFill = document.getElementById('scoreBarFill');
const evalChecklist = document.getElementById('evalChecklist');
const loaderOverlay = document.getElementById('loaderOverlay');
const loaderText = document.getElementById('loaderText');

const selfCorrectPromptArea = document.getElementById('selfCorrectPromptArea');
const agentLogContainer = document.getElementById('agentLogContainer');
const agentTimeline = document.getElementById('agentTimeline');

// -------------------------------------------------------------
// Initialization
// -------------------------------------------------------------
window.addEventListener('DOMContentLoaded', async () => {
    // 1. Initial values
    tempVal.textContent = temperatureRange.value;
    
    // 2. Fetch Templates from FastAPI backend
    try {
        const response = await fetch(`${BACKEND_URL}/api/templates`);
        if (!response.ok) throw new Error("Could not fetch templates");
        templatesList = await response.json();
        
        // Populate select element
        templatesList.forEach(t => {
            const opt = document.createElement('option');
            opt.value = t.id;
            opt.textContent = t.name;
            templateSelector.appendChild(opt);
        });
    } catch (err) {
        console.error("Backend offline. Loading pre-defined client templates.", err);
        // Fallback static templates in case backend is offline at load time
        templatesList = getStaticTemplates();
        templatesList.forEach(t => {
            const opt = document.createElement('option');
            opt.value = t.id;
            opt.textContent = t.name;
            templateSelector.appendChild(opt);
        });
    }

    // Set first template as default
    if (templatesList.length > 0) {
        templateSelector.value = templatesList[0].id;
        loadTemplate(templatesList[0].id);
    }
    
    // 3. Register Event Listeners
    setupEventListeners();
});

// -------------------------------------------------------------
// Setup Event Listeners
// -------------------------------------------------------------
function setupEventListeners() {
    // API key listener to toggle visual Mode indicator
    apiKeyInput.addEventListener('input', () => {
        const key = apiKeyInput.value.trim();
        if (key) {
            modeBadge.textContent = "Live API Mode";
            modeBadge.className = "mode-badge live";
        } else {
            modeBadge.textContent = "Simulation Mode";
            modeBadge.className = "mode-badge simulated";
        }
    });

    // Template Selector change
    templateSelector.addEventListener('change', (e) => {
        loadTemplate(e.target.value);
    });

    // Temp range updates label
    temperatureRange.addEventListener('input', (e) => {
        tempVal.textContent = e.target.value;
    });

    // Show/hide Json Schema settings
    enforceJsonCheckbox.addEventListener('change', (e) => {
        if (e.target.checked) {
            schemaEditorContainer.classList.remove('hidden');
        } else {
            schemaEditorContainer.classList.add('hidden');
        }
    });

    // Tab switching
    playgroundTabBtn.addEventListener('click', () => {
        switchTab('playground');
    });
    selfCorrectTabBtn.addEventListener('click', () => {
        switchTab('self-correct');
    });

    // Show/hide few-shot template
    techniqueSelector.addEventListener('change', (e) => {
        if (e.target.value === 'few-shot') {
            fewShotSetupContainer.classList.remove('hidden');
            if (fewShotExamples.length === 0) {
                addFewShotExample();
            }
        } else {
            fewShotSetupContainer.classList.add('hidden');
        }
    });

    // Add example btn
    addExampleBtn.addEventListener('click', () => {
        addFewShotExample();
    });

    // Execution triggers
    runPromptBtn.addEventListener('click', executePromptWorkflow);
    runSelfCorrectBtn.addEventListener('click', executeSelfCorrectionWorkflow);
    
    // Copy output
    copyOutputBtn.addEventListener('click', () => {
        navigator.clipboard.writeText(outputPre.textContent);
        const icon = copyOutputBtn.querySelector('i');
        icon.className = "fa-solid fa-check";
        setTimeout(() => {
            icon.className = "fa-regular fa-copy";
        }, 1500);
    });
}

// -------------------------------------------------------------
// Main Core Actions
// -------------------------------------------------------------
function loadTemplate(templateId) {
    activeTemplate = templatesList.find(t => t.id === templateId);
    
    if (!activeTemplate) {
        // Clear all fields for custom templates
        systemPromptArea.value = "";
        userInputTemplateArea.value = "";
        variablesContainer.innerHTML = '<div class="empty-state">No variables required for custom prompts.</div>';
        enforceJsonCheckbox.checked = false;
        schemaEditorContainer.classList.add('hidden');
        schemaTextArea.value = "";
        return;
    }
    
    // Fill text areas
    systemPromptArea.value = activeTemplate.system_prompt;
    userInputTemplateArea.value = activeTemplate.user_input_template;
    
    // Sync JSON schema configuration
    if (activeTemplate.default_schema) {
        enforceJsonCheckbox.checked = true;
        schemaEditorContainer.classList.remove('hidden');
        schemaTextArea.value = activeTemplate.default_schema;
    } else {
        enforceJsonCheckbox.checked = false;
        schemaEditorContainer.classList.add('hidden');
        schemaTextArea.value = "";
    }
    
    // Sync Self-correction prompt helper
    selfCorrectPromptArea.value = activeTemplate.system_prompt + "\n\n" + activeTemplate.user_input_template;
    
    // Render dynamic variables fields
    variablesContainer.innerHTML = "";
    if (activeTemplate.variables && activeTemplate.variables.length > 0) {
        activeTemplate.variables.forEach(v => {
            const wrapper = document.createElement('div');
            wrapper.className = "variable-item";
            
            const label = document.createElement('label');
            label.textContent = v.label;
            
            const input = document.createElement('textarea');
            input.id = `var_${v.name}`;
            input.value = v.default || "";
            input.rows = 3;
            
            wrapper.appendChild(label);
            wrapper.appendChild(input);
            variablesContainer.appendChild(wrapper);
        });
    } else {
        variablesContainer.innerHTML = '<div class="empty-state">No variables required.</div>';
    }
}

function switchTab(tabName) {
    if (tabName === 'playground') {
        playgroundTabBtn.classList.add('active');
        selfCorrectTabBtn.classList.remove('active');
        playgroundTab.classList.remove('hidden');
        selfCorrectTab.classList.add('hidden');
    } else {
        playgroundTabBtn.classList.remove('active');
        selfCorrectTabBtn.classList.add('active');
        playgroundTab.classList.add('hidden');
        selfCorrectTab.classList.remove('hidden');
    }
}

// Few shot examples management
function addFewShotExample(inputVal = "", outputVal = "") {
    const id = Date.now() + Math.random().toString(36).substr(2, 9);
    
    const block = document.createElement('div');
    block.className = "example-block";
    block.dataset.id = id;
    
    block.innerHTML = `
        <button type="button" class="btn-icon delete-ex-btn" onclick="removeFewShotExample('${id}')">
            <i class="fa-solid fa-trash"></i> Delete Example
        </button>
        <div class="example-fields">
            <label>Example Input</label>
            <textarea class="ex-input" placeholder="Input variables compiled...">${inputVal}</textarea>
            <label>Example Expected Output</label>
            <textarea class="ex-output" placeholder="Expected LLM Output...">${outputVal}</textarea>
        </div>
    `;
    
    fewShotExamplesList.appendChild(block);
    fewShotExamples.push({ id, input: inputVal, output: outputVal });
}

window.removeFewShotExample = function(id) {
    const block = fewShotExamplesList.querySelector(`[data-id="${id}"]`);
    if (block) block.remove();
    fewShotExamples = fewShotExamples.filter(x => x.id !== id);
};

// -------------------------------------------------------------
// API Server Communications
// -------------------------------------------------------------
async function executePromptWorkflow() {
    loaderText.textContent = "Compiling prompt assets & querying LLM...";
    loaderOverlay.classList.remove('hidden');
    
    // Gather variables
    const variables = [];
    if (activeTemplate && activeTemplate.variables) {
        activeTemplate.variables.forEach(v => {
            const inputField = document.getElementById(`var_${v.name}`);
            if (inputField) {
                variables.push({
                    name: v.name,
                    value: inputField.value
                });
            }
        });
    }

    // Gather few-shot examples
    const examples = [];
    if (techniqueSelector.value === 'few-shot') {
        const blocks = fewShotExamplesList.querySelectorAll('.example-block');
        blocks.forEach(b => {
            examples.push({
                input: b.querySelector('.ex-input').value,
                output: b.querySelector('.ex-output').value
            });
        });
    }

    const payload = {
        model: modelSelector.value,
        system_prompt: systemPromptArea.value,
        user_input_template: userInputTemplateArea.value,
        variables: variables,
        technique: techniqueSelector.value,
        few_shot_examples: examples,
        temperature: parseFloat(temperatureRange.value),
        enforce_json: enforceJsonCheckbox.checked,
        json_schema: enforceJsonCheckbox.checked ? schemaTextArea.value : null,
        api_key: apiKeyInput.value.trim() || null
    };

    try {
        const response = await fetch(`${BACKEND_URL}/api/execute`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            const errBody = await response.json();
            throw new Error(errBody.detail || "Server responded with error code.");
        }

        const data = await response.json();
        
        // Render Response
        outputPre.textContent = data.output;
        
        // Update stats
        metaLatency.textContent = `${data.meta.latency_seconds}s`;
        metaInputTokens.textContent = data.meta.input_tokens;
        metaOutputTokens.textContent = data.meta.output_tokens;
        metaScore.textContent = `${data.evaluation.overall_score}%`;
        
        // Update Score Bar
        scoreBarFill.style.width = `${data.evaluation.overall_score}%`;
        if (data.evaluation.overall_score >= 80) {
            scoreBarFill.style.background = "linear-gradient(90deg, #6366f1, #10b981)";
        } else if (data.evaluation.overall_score >= 50) {
            scoreBarFill.style.background = "linear-gradient(90deg, #6366f1, #f59e0b)";
        } else {
            scoreBarFill.style.background = "linear-gradient(90deg, #f43f5e, #f59e0b)";
        }

        // Render scorecard items
        renderScorecard(data.evaluation.checks);

    } catch (err) {
        outputPre.textContent = `[EXECUTION FAILURE]: ${err.message}`;
        metaLatency.textContent = "—";
        metaInputTokens.textContent = "—";
        metaOutputTokens.textContent = "—";
        metaScore.textContent = "Error";
        scoreBarFill.style.width = "0%";
        evalChecklist.innerHTML = `<div class="eval-card failed"><div class="eval-icon failed"><i class="fa-solid fa-triangle-exclamation"></i></div><div class="eval-details"><div class="eval-title">Execution Error</div><div class="eval-desc">${err.message}</div></div></div>`;
    } finally {
        loaderOverlay.classList.add('hidden');
    }
}

async function executeSelfCorrectionWorkflow() {
    loaderText.textContent = "Initializing self-correcting agent loop...";
    loaderOverlay.classList.remove('hidden');
    agentLogContainer.classList.remove('hidden');
    agentTimeline.innerHTML = "";

    // Set schema
    let schemaObj = { required: ["issues", "refactored_code"] };
    try {
        if (schemaTextArea.value) {
            schemaObj = JSON.parse(schemaTextArea.value);
        }
    } catch(e) {}

    const payload = {
        model: modelSelector.value,
        prompt: selfCorrectPromptArea.value,
        expected_schema: schemaObj,
        api_key: apiKeyInput.value.trim() || null
    };

    try {
        const response = await fetch(`${BACKEND_URL}/api/self-correct`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            const errBody = await response.json();
            throw new Error(errBody.detail || "Agent loop failed.");
        }

        const data = await response.json();
        
        // Render final output in playground
        outputPre.textContent = data.final_output;
        
        // Update stats summary
        metaLatency.textContent = `Loop End`;
        metaInputTokens.textContent = "Simulated";
        metaOutputTokens.textContent = "Simulated";
        metaScore.textContent = data.status === 'completed' ? "100%" : "Failed";
        scoreBarFill.style.width = data.status === 'completed' ? "100%" : "30%";

        // Populate Timeline
        data.iterations.forEach(iter => {
            const node = document.createElement('div');
            node.className = `timeline-node ${iter.status === 'PASSED' ? 'passed' : 'failed'}`;
            
            node.innerHTML = `
                <div class="timeline-dot"></div>
                <div class="node-card">
                    <div class="node-header">
                        <span>Iteration ${iter.round} (LLM Call)</span>
                        <span class="node-status ${iter.status === 'PASSED' ? 'passed' : 'failed'}">${iter.status}</span>
                    </div>
                    <div class="node-prompt-summary">
                        <strong>Payload prompt snippet:</strong><br>
                        ${iter.prompt_sent.substring(0, 120)}...
                    </div>
                    <div class="node-output">${iter.raw_output}</div>
                    ${iter.feedback ? `<div class="node-feedback"><strong>Validation Feedback sent to LLM:</strong><br>${iter.feedback}</div>` : ''}
                </div>
            `;
            agentTimeline.appendChild(node);
        });

    } catch (err) {
        agentTimeline.innerHTML = `<div class="timeline-node failed"><div class="timeline-dot"></div><div class="node-card"><div class="node-header">Loop Error</div><div class="node-desc" style="color:var(--rose);">${err.message}</div></div></div>`;
    } finally {
        loaderOverlay.classList.add('hidden');
    }
}

// -------------------------------------------------------------
// Helpers
// -------------------------------------------------------------
function renderScorecard(checks) {
    evalChecklist.innerHTML = "";
    if (!checks || checks.length === 0) {
        evalChecklist.innerHTML = '<div class="empty-state">No items matched evaluation specs.</div>';
        return;
    }

    checks.forEach(c => {
        const card = document.createElement('div');
        card.className = `eval-card ${c.passed ? 'passed' : 'failed'}`;
        
        card.innerHTML = `
            <div class="eval-icon ${c.passed ? 'passed' : 'failed'}">
                <i class="fa-solid ${c.passed ? 'fa-circle-check' : 'fa-circle-xmark'}"></i>
            </div>
            <div class="eval-details">
                <div class="eval-title">${c.metric} (Weight: ${c.weight}%)</div>
                <div class="eval-desc">${c.description}</div>
                ${c.error_log ? `<div class="eval-error">${c.error_log}</div>` : ''}
            </div>
        `;
        evalChecklist.appendChild(card);
    });
}

// Fallback templates in case API server isn't running on page refresh
function getStaticTemplates() {
    return [
        {
            id: "code-reviewer",
            name: "Security & Code Reviewer",
            description: "Reviews code snippet for security holes, bad performance, and outputs refactored code.",
            system_prompt: "You are an elite Senior Security & Code Auditor. Analyze the provided code for security vulnerability, efficiency, and robustness. You must respond ONLY with a JSON object conforming to this schema:\n{\n  \"issues\": [\n    {\n      \"severity\": \"high\" | \"medium\" | \"low\",\n      \"type\": \"security\" | \"performance\" | \"style\",\n      \"line\": number,\n      \"description\": \"string\",\n      \"fix\": \"string\"\n    }\n  ],\n  \"refactored_code\": \"string\"\n}\nDo not wrap output in markdown code blocks.",
            user_input_template: "Code to review:\n```python\n{{code_snippet}}\n```",
            variables: [
                {
                    "name": "code_snippet",
                    "label": "Code Snippet",
                    "default": "def fetch_data(user_ids):\n    for id in user_ids:\n        # Bad query construction\n        cursor.execute(\"SELECT * FROM users WHERE user_id = '\" + id + \"'\")\n        result = cursor.fetchone()\n        print(result)"
                }
            ],
            default_schema: "{\n  \"type\": \"object\",\n  \"properties\": {\n    \"issues\": {\n      \"type\": \"array\",\n      \"items\": {\n        \"type\": \"object\",\n        \"properties\": {\n          \"severity\": {\"type\": \"string\"},\n          \"type\": {\"type\": \"string\"},\n          \"line\": {\"type\": \"number\"},\n          \"description\": {\"type\": \"string\"},\n          \"fix\": {\"type\": \"string\"}\n        },\n        \"required\": [\"severity\", \"type\", \"description\"]\n      }\n    },\n    \"refactored_code\": {\"type\": \"string\"}\n  },\n  \"required\": [\"issues\", \"refactored_code\"]\n}"
        }
    ];
}
