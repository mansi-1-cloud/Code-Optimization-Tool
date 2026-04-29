"""
Flask Backend API
Multi-Language Code Optimization Tool API Server

Endpoints:
    POST /optimize - Optimize source code
    GET /health - Server health check
"""

from flask import Flask, request, jsonify, render_template_string, send_from_directory
from flask_cors import CORS
import os
import re
import sys
import uuid

# Add optimizer module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'optimizer'))

from optimizer import (
    CodeOptimizer,
    LanguageSpecificOptimizer,
    LanguageDetector,
    LanguageValidator,
    parse_expression
)
from optimizer.simulator import CodeSimulator
from optimizer.ast_utils import BinaryOpNode, NumberNode, VariableNode

# Initialize Flask app
app = Flask(__name__)
app.secret_key = 'code-optimizer-student-demo'
CORS(app)  # Enable CORS for all routes

# Configuration
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5MB max upload
SUPPORTED_LANGUAGES = ['java', 'c', 'cpp', 'c++']
FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'frontend'))
RESULT_STORE = {}


def _format_optimization_type(opt_type):
    """Convert internal optimization names into readable labels."""
    names = {
        'constant_folding': 'Constant Folding',
        'dead_code_elimination': 'Dead Code Elimination',
        'dead_code_removal': 'Dead Code Elimination',
        'unused_variable_removal': 'Unused Variable Removal',
        'redundant_assignment_removal': 'Redundant Assignment Removal',
        'algebraic_simplification': 'Algebraic Simplification',
        'loop_invariant_code_motion': 'Loop Invariant Code Motion',
        'loop_elimination': 'Loop Elimination',
        'function_inlining': 'Function Inlining',
        'duplicate_call_removal': 'Duplicate Call Removal',
        'variable_combination': 'Variable Combination'
    }
    return names.get(opt_type, opt_type.replace('_', ' ').title())


def _extract_arithmetic_expressions(code):
    """Find simple assignment expressions that are useful for parse-tree display."""
    expressions = []
    seen = set()
    assign_pattern = re.compile(
        r'^\s*(?:(?:const|static|final|unsigned|signed|long|short|int|float|double|char|boolean|bool|String|auto)\s+)*'
        r'[A-Za-z_]\w*\s*=\s*([^;]+);?\s*$'
    )

    for line in code.split('\n'):
        clean_line = line.split('//')[0].strip()
        if not clean_line:
            continue

        match = assign_pattern.match(clean_line)
        if not match:
            continue

        expression = match.group(1).strip()
        if not re.search(r'[\+\-\*/%]', expression):
            continue

        if expression not in seen:
            seen.add(expression)
            expressions.append(expression)

    return expressions


def _build_simple_parse_tree(code):
    """Create a teacher-friendly parse tree report for arithmetic assignments."""
    expressions = _extract_arithmetic_expressions(code)
    if not expressions:
        return 'No arithmetic expression found in assignments.'

    tree_blocks = []
    for expression in expressions[:8]:
        ast = parse_expression(expression)
        if ast is None:
            tree_blocks.append(f'Expression: {expression}\nParse tree: Not available')
            continue

        tree_blocks.append(
            f'Expression: {expression}\n' + '\n'.join(_expression_tree(ast))
        )

    return '\n\n'.join(tree_blocks)


def _estimate_loop_iterations(line):
    """Estimate loop iterations using simple numeric for-loop bounds."""
    match = re.search(
        r'for\s*\([^;]*=\s*(\d+)\s*;\s*[A-Za-z_]\w*\s*(<=|<)\s*(\d+)',
        line
    )
    if not match:
        return 10

    start = int(match.group(1))
    operator = match.group(2)
    end = int(match.group(3))
    iterations = end - start
    if operator == '<=':
        iterations += 1
    return max(iterations, 1)


def _estimate_execution_time(code):
    """
    Estimate execution time without running source code.
    The formula is intentionally simple for viva explanation.
    """
    useful_lines = []
    loop_cost = 0.0

    for line in code.split('\n'):
        clean_line = line.split('//')[0].strip()
        if not clean_line or clean_line.startswith('#'):
            continue

        useful_lines.append(clean_line)
        if re.search(r'\bfor\s*\(', clean_line):
            loop_cost += _estimate_loop_iterations(clean_line) * 0.05
        elif re.search(r'\bwhile\s*\(', clean_line):
            loop_cost += 10 * 0.05

    joined_code = '\n'.join(useful_lines)
    operation_count = len(re.findall(r'[\+\-\*/%]', joined_code))
    assignment_count = len(re.findall(r'(?<![=!<>])=(?!=)', joined_code))
    condition_count = len(re.findall(r'\b(if|for|while|switch)\b', joined_code))

    estimated_time = (
        len(useful_lines) * 0.08
        + operation_count * 0.04
        + assignment_count * 0.03
        + condition_count * 0.05
        + loop_cost
    )
    return round(max(estimated_time, 0.01), 2)


def _build_result_data(code, language):
    """Run optimization and prepare all data needed by result and graph pages."""
    optimizer = CodeOptimizer(language)
    result = optimizer.optimize(code)
    optimized_code = result['optimized_code']
    report = optimizer.get_optimization_report(code, optimized_code)

    original_time = _estimate_execution_time(code)
    optimized_time = _estimate_execution_time(optimized_code)
    time_reduced = round(max(original_time - optimized_time, 0), 2)
    categories = report['optimization_categories']

    return {
        'original_code': code,
        'optimized_code': optimized_code,
        'language': language,
        'parse_tree': _build_simple_parse_tree(code),
        'optimizations': result['optimizations_applied'],
        'statistics': {
            'total_optimizations': report['total_optimizations'],
            'optimization_categories': categories,
            'optimization_category_labels': {
                key: _format_optimization_type(key)
                for key in categories
            }
        },
        'time': {
            'original_time': original_time,
            'optimized_time': optimized_time,
            'time_reduced': time_reduced
        }
    }


def _save_result_data(data):
    """Store result data in memory for the graph page."""
    result_id = str(uuid.uuid4())
    RESULT_STORE[result_id] = data

    # Keep memory usage low for classroom/demo usage.
    if len(RESULT_STORE) > 25:
        oldest_key = next(iter(RESULT_STORE))
        RESULT_STORE.pop(oldest_key, None)

    return result_id


RESULT_PAGE_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Optimization Result</title>
    <style>
        body {
            margin: 0;
            font-family: Verdana, Geneva, Tahoma, sans-serif;
            background: #eef4f8;
            color: #223042;
            font-size: 14px;
        }
        .page {
            width: min(1450px, calc(100% - 32px));
            margin: 0 auto;
            padding: 18px 0 32px;
        }
        .header,
        .card {
            background: #f6fbf9;
            border: 1px solid #cbd8e3;
        }
        .header {
            padding: 18px 20px;
            border-top: 4px solid #0f766e;
            margin-bottom: 16px;
        }
        h1, h2, h3 {
            margin: 0;
            color: #0f172a;
        }
        .header p {
            margin: 6px 0 0;
            color: #64748b;
        }
        .actions {
            margin-top: 14px;
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }
        .btn {
            display: inline-block;
            padding: 9px 13px;
            border: 1px solid #115e59;
            background: #0f766e;
            color: white;
            text-decoration: none;
            font-weight: 700;
        }
        .btn.secondary {
            background: #f6fbf9;
            color: #115e59;
        }
        .grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 16px;
        }
        .result-layout {
            display: grid;
            grid-template-columns: minmax(0, 1fr) 330px;
            gap: 16px;
            align-items: start;
        }
        .result-sidebar {
            position: sticky;
            top: 16px;
        }
        .card {
            padding: 14px;
            margin-bottom: 16px;
        }
        .card h2 {
            font-size: 17px;
            padding-bottom: 10px;
            margin-bottom: 12px;
            border-bottom: 1px solid #cbd8e3;
        }
        pre {
            margin: 0;
            min-height: 260px;
            padding: 12px;
            overflow: auto;
            white-space: pre-wrap;
            background: #0f172a;
            color: #d9f5f0;
            border: 1px solid #0f172a;
            font-family: Menlo, Monaco, Consolas, "Courier New", monospace;
            line-height: 1.55;
        }
        .parse-tree pre {
            min-height: 160px;
            background: #0f172a;
            color: #e5e7eb;
        }
        .stats {
            display: grid;
            gap: 10px;
        }
        .stat-box {
            padding: 12px;
            background: #eaf5f2;
            border: 1px solid #cbd8e3;
        }
        .stat-box span {
            display: block;
            color: #64748b;
            margin-bottom: 5px;
        }
        .stat-box strong {
            font-size: 20px;
            color: #0f172a;
        }
        .category-list {
            display: grid;
            gap: 8px;
        }
        .category {
            display: block;
            padding: 7px 9px;
            background: #d9f5f0;
            border: 1px solid #99d8cf;
            color: #115e59;
            font-weight: 700;
        }
        .optimization-list {
            display: grid;
            gap: 10px;
        }
        .optimization-row {
            padding: 10px;
            background: #eaf5f2;
            border: 1px solid #cbd8e3;
        }
        .optimization-top {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 8px;
        }
        .line-pill,
        .type-pill {
            display: inline-block;
            padding: 3px 7px;
            font-size: 12px;
            font-weight: 700;
        }
        .line-pill {
            background: #f6fbf9;
            border: 1px solid #cbd8e3;
            color: #64748b;
        }
        .type-pill {
            background: #d9f5f0;
            color: #115e59;
        }
        .optimization-row p {
            margin: 4px 0;
            line-height: 1.5;
        }
        .optimization-row code {
            padding: 1px 4px;
            background: #e0f7f2;
            border: 1px solid #cbd8e3;
            font-family: Menlo, Monaco, Consolas, "Courier New", monospace;
        }
        .time-box strong {
            font-family: Menlo, Monaco, Consolas, "Courier New", monospace;
        }
        @media (max-width: 800px) {
            .result-layout,
            .grid,
            .stats {
                grid-template-columns: 1fr;
            }
            .result-sidebar {
                position: static;
            }
        }
    </style>
</head>
<body>
    <div class="page">
        <div class="header">
            <h1>Optimization Result</h1>
            <p>Language: {{ language|upper }} | This page is generated from the code submitted on the input page.</p>
            <div class="actions">
                <a class="btn" href="/graph?id={{ result_id }}" target="_blank">Show Graph</a>
                <a class="btn secondary" href="/" target="_blank">Open Input Page</a>
            </div>
        </div>

        <div class="result-layout">
            <main class="result-main">
                <div class="grid">
                    <section class="card">
                        <h2>Original Code</h2>
                        <pre>{{ original_code }}</pre>
                    </section>

                    <section class="card">
                        <h2>Optimized Code</h2>
                        <pre>{{ optimized_code }}</pre>
                    </section>
                </div>

                <section class="card parse-tree">
                    <h2>Parse Tree</h2>
                    <pre>{{ parse_tree }}</pre>
                </section>

                <section class="card">
                    <h2>Optimizations Applied</h2>
                    <div class="optimization-list">
                        {% if optimization_rows %}
                            {% for opt in optimization_rows %}
                                <div class="optimization-row">
                                    <div class="optimization-top">
                                        <span class="line-pill">Line {{ opt.line_number }}</span>
                                        <span class="type-pill">{{ opt.type_label }}</span>
                                    </div>
                                    <p>{{ opt.optimization }}</p>
                                    <p><strong>Before:</strong> <code>{{ opt.before }}</code></p>
                                    <p><strong>After:</strong> <code>{{ opt.after }}</code></p>
                                </div>
                            {% endfor %}
                        {% else %}
                            <p>No line-wise optimization details available.</p>
                        {% endif %}
                    </div>
                </section>
            </main>

            <aside class="result-sidebar">
                <section class="card">
                    <h2>Optimization Statistics</h2>
                    <div class="stats">
                        <div class="stat-box">
                            <span>Number of optimizations applied</span>
                            <strong>{{ total_optimizations }}</strong>
                        </div>
                        <div class="stat-box time-box">
                            <span>Original Time</span>
                            <strong>{{ original_time }} ms</strong>
                        </div>
                        <div class="stat-box time-box">
                            <span>Optimized Time</span>
                            <strong>{{ optimized_time }} ms</strong>
                        </div>
                        <div class="stat-box time-box">
                            <span>Time Reduced</span>
                            <strong>{{ time_reduced }} ms</strong>
                        </div>
                    </div>
                </section>

                <section class="card">
                    <h2>Types of Optimizations Used</h2>
                    <div class="category-list">
                        {% if categories %}
                            {% for key, count in categories.items() %}
                                <span class="category">{{ category_labels[key] }}: {{ count }}</span>
                            {% endfor %}
                        {% else %}
                            <span>No optimization technique was applied.</span>
                        {% endif %}
                    </div>
                </section>
            </aside>
        </div>
    </div>
</body>
</html>
"""


GRAPH_PAGE_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Optimization Graph</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        body {
            margin: 0;
            font-family: Verdana, Geneva, Tahoma, sans-serif;
            background: #eef4f8;
            color: #223042;
            font-size: 14px;
        }
        .page {
            width: min(1100px, calc(100% - 32px));
            margin: 0 auto;
            padding: 18px 0 32px;
        }
        .header,
        .card {
            background: #f6fbf9;
            border: 1px solid #cbd8e3;
        }
        .header {
            padding: 18px 20px;
            border-top: 4px solid #0f766e;
            margin-bottom: 16px;
        }
        h1, h2 {
            margin: 0;
            color: #0f172a;
        }
        .header p {
            margin: 6px 0 0;
            color: #64748b;
        }
        .grid {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 16px;
        }
        .card {
            padding: 14px;
            margin-bottom: 16px;
        }
        .card h2 {
            font-size: 17px;
            padding-bottom: 10px;
            margin-bottom: 12px;
            border-bottom: 1px solid #cbd8e3;
        }
        .values {
            margin-top: 12px;
            display: grid;
            gap: 8px;
        }
        .value-row {
            display: flex;
            justify-content: space-between;
            gap: 12px;
            padding: 8px;
            background: #eaf5f2;
            border: 1px solid #cbd8e3;
        }
        .value-row strong {
            font-family: Menlo, Monaco, Consolas, "Courier New", monospace;
        }
        .btn {
            display: inline-block;
            margin-top: 14px;
            padding: 9px 13px;
            border: 1px solid #115e59;
            background: #0f766e;
            color: white;
            text-decoration: none;
            font-weight: 700;
        }
        @media (max-width: 850px) {
            .grid {
                grid-template-columns: 1fr;
            }
        }
    </style>
</head>
<body>
    <div class="page">
        <div class="header">
            <h1>Optimization Comparison Graphs</h1>
            <p>Visual comparison of estimated execution time and optimization technique usage.</p>
            <a class="btn" href="/result?id={{ result_id }}" target="_blank">Open Result Page</a>
        </div>

        <div class="grid">
            <section class="card">
                <h2>Original vs Optimized Time</h2>
                <canvas id="timeChart"></canvas>
                <div class="values">
                    <div class="value-row"><span>Original Time</span><strong>{{ original_time }} ms</strong></div>
                    <div class="value-row"><span>Optimized Time</span><strong>{{ optimized_time }} ms</strong></div>
                    <div class="value-row"><span>Time Reduced</span><strong>{{ time_reduced }} ms</strong></div>
                </div>
            </section>

            <section class="card">
                <h2>Impact of Optimization Techniques</h2>
                <canvas id="impactChart"></canvas>
                <div class="values">
                    {% for label, count in category_rows %}
                        <div class="value-row"><span>{{ label }}</span><strong>{{ count }}</strong></div>
                    {% endfor %}
                </div>
            </section>
        </div>
    </div>

    <script>
        const timeLabels = ['Original Code', 'Optimized Code'];
        const timeValues = {{ time_values|tojson }};
        const categoryLabels = {{ category_labels|tojson }};
        const categoryValues = {{ category_values|tojson }};

        new Chart(document.getElementById('timeChart'), {
            type: 'bar',
            data: {
                labels: timeLabels,
                datasets: [{
                    label: 'Estimated Time (ms)',
                    data: timeValues,
                    backgroundColor: ['#ef4444', '#22c55e']
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { display: false },
                    title: { display: true, text: 'Execution Time Comparison' }
                },
                scales: {
                    y: { beginAtZero: true, title: { display: true, text: 'Milliseconds' } }
                }
            }
        });

        new Chart(document.getElementById('impactChart'), {
            type: 'bar',
            data: {
                labels: categoryLabels,
                datasets: [{
                    label: 'Number of Changes',
                    data: categoryValues,
                    backgroundColor: '#0f766e'
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { display: false },
                    title: { display: true, text: 'Optimization Technique Contribution' }
                },
                scales: {
                    y: { beginAtZero: true, ticks: { precision: 0 } }
                }
            }
        });
    </script>
</body>
</html>
"""


@app.route('/', methods=['GET'])
def input_page():
    """Serve the existing input page from Flask."""
    return send_from_directory(FRONTEND_DIR, 'index.html')


@app.route('/style.css', methods=['GET'])
def frontend_css():
    """Serve frontend CSS when using Flask as the web server."""
    return send_from_directory(FRONTEND_DIR, 'style.css')


@app.route('/script.js', methods=['GET'])
def frontend_js():
    """Serve frontend JavaScript when using Flask as the web server."""
    return send_from_directory(FRONTEND_DIR, 'script.js')


@app.route('/result', methods=['GET', 'POST'])
def result_page():
    """Display optimization result in a separate browser tab."""
    if request.method == 'POST':
        code = request.form.get('code', '').strip()
        language = request.form.get('language', 'java').lower()

        if not code:
            return 'No code received. Please go back and enter code.', 400

        if language not in SUPPORTED_LANGUAGES:
            language = 'java'

        data = _build_result_data(code, language)
        result_id = _save_result_data(data)
    else:
        result_id = request.args.get('id', '')
        data = RESULT_STORE.get(result_id)
        if data is None:
            return 'Result data not found. Please optimize code again from the input page.', 404

    return render_template_string(
        RESULT_PAGE_TEMPLATE,
        result_id=result_id,
        language=data['language'],
        original_code=data['original_code'],
        optimized_code=data['optimized_code'],
        parse_tree=data['parse_tree'],
        total_optimizations=data['statistics']['total_optimizations'],
        categories=data['statistics']['optimization_categories'],
        category_labels=data['statistics']['optimization_category_labels'],
        original_time=data['time']['original_time'],
        optimized_time=data['time']['optimized_time'],
        time_reduced=data['time']['time_reduced'],
        optimization_rows=[
            {
                'line_number': opt.get('line_number', '-'),
                'type_label': _format_optimization_type(opt.get('type', 'unknown')),
                'optimization': opt.get('optimization', ''),
                'before': opt.get('before', ''),
                'after': opt.get('after', '')
            }
            for opt in data.get('optimizations', [])
        ]
    )


@app.route('/graph', methods=['GET'])
def graph_page():
    """Show simple Chart.js graphs for the latest optimization result."""
    result_id = request.args.get('id', '')
    data = RESULT_STORE.get(result_id)
    if data is None:
        return 'Graph data not found. Please open graph from the result page.', 404

    categories = data['statistics']['optimization_categories']
    category_label_map = data['statistics']['optimization_category_labels']
    category_labels = [category_label_map[key] for key in categories]
    category_values = list(categories.values())

    if not category_labels:
        category_labels = ['No Optimization Applied']
        category_values = [0]

    category_rows = list(zip(category_labels, category_values))

    return render_template_string(
        GRAPH_PAGE_TEMPLATE,
        result_id=result_id,
        original_time=data['time']['original_time'],
        optimized_time=data['time']['optimized_time'],
        time_reduced=data['time']['time_reduced'],
        time_values=[
            data['time']['original_time'],
            data['time']['optimized_time']
        ],
        category_labels=category_labels,
        category_values=category_values,
        category_rows=category_rows
    )


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'service': 'Code Optimizer API',
        'version': '1.0.0'
    }), 200


@app.route('/optimize', methods=['POST'])
def optimize():
    """
    Main optimization endpoint
    
    Request JSON:
    {
        "code": "source code string",
        "language": "java|c|cpp|c++",
        "extension": ".java" (optional)
    }
    
    Response JSON:
    {
        "success": true,
        "optimized_code": "optimized code string",
        "language": "detected language",
        "optimizations_applied": [
            {
                "type": "constant_folding",
                "line_number": 5,
                "optimization": "description"
            }
        ],
        "statistics": {
            "original_lines": 20,
            "optimized_lines": 18,
            "lines_saved": 2,
            "total_optimizations": 5
        }
    }
    """
    try:
        # Validate request
        if not request.json:
            return jsonify({
                'success': False,
                'error': 'Request must be JSON'
            }), 400
        
        # Extract parameters
        code = request.json.get('code', '').strip()
        language = request.json.get('language', 'java').lower()
        file_extension = request.json.get('extension', '').lower()
        
        # Validate code
        if not code:
            return jsonify({
                'success': False,
                'error': 'Code cannot be empty'
            }), 400
        
        # Detect language from extension if provided
        if file_extension:
            ext_map = {
                '.java': 'java',
                '.cpp': 'cpp',
                '.cc': 'cpp',
                '.cxx': 'cpp',
                '.c': 'c',
                '.h': 'c'
            }
            if file_extension in ext_map:
                language = ext_map[file_extension]
        
        # Validate language
        if language not in SUPPORTED_LANGUAGES:
            return jsonify({
                'success': False,
                'error': f'Unsupported language: {language}. Supported: {", ".join(SUPPORTED_LANGUAGES)}'
            }), 400
        
        # Perform optimization
        optimizer = CodeOptimizer(language)
        result = optimizer.optimize(code)
        
        # Generate report
        report = optimizer.get_optimization_report(code, result['optimized_code'])
        simulator = CodeSimulator(language)
        original_exec = simulator.simulate(code)
        optimized_exec = simulator.simulate(result['optimized_code'])

        outputs_match = original_exec['output'] == optimized_exec['output']
        
        return jsonify({
            'success': True,
            'optimized_code': result['optimized_code'],
            'language': language,
            'optimizations_applied': result['optimizations_applied'],
            'ast_insights': result.get('ast_insights', {}),
            'statistics': {
                'total_optimizations': report['total_optimizations'],
                'original_lines': report['original_lines'],
                'optimized_lines': report['optimized_lines'],
                'lines_saved': report['lines_saved'],
                'line_reduction_percentage': report['line_reduction_percentage'],
                'line_optimization_stats': report.get('line_optimization_stats', []),
                'optimization_categories': report['optimization_categories']
            },
            'output_comparison': {
                'original_output': original_exec['output'],
                'optimized_output': optimized_exec['output'],
                'outputs_match': outputs_match,
                'original_simulated': original_exec['simulated'],
                'optimized_simulated': optimized_exec['simulated'],
                'simulation_notes': {
                    'original_errors': original_exec['errors'],
                    'optimized_errors': optimized_exec['errors']
                }
            }
        }), 200
    
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Optimization failed: {str(e)}'
        }), 500


@app.route('/supported-languages', methods=['GET'])
def supported_languages():
    """Get list of supported languages"""
    return jsonify({
        'supported_languages': SUPPORTED_LANGUAGES,
        'optimizations': [
            'constant_folding',
            'dead_code_elimination',
            'redundant_assignment_removal',
            'algebraic_simplification',
            'loop_invariant_code_motion',
            'unused_variable_removal',
            'loop_elimination',
            'function_inlining',
            'duplicate_call_removal'
        ]
    }), 200


def _expression_tree(node, prefix='', is_last=True):
    connector = '└── ' if is_last else '├── '
    if isinstance(node, NumberNode):
        label = f'NUM({node.value})'
    elif isinstance(node, VariableNode):
        label = f'VAR({node.name})'
    elif isinstance(node, BinaryOpNode):
        label = f'OP({node.op})'
    else:
        label = 'UNKNOWN'

    lines = [f"{prefix}{connector}{label}"]
    child_prefix = f"{prefix}{'    ' if is_last else '│   '}"

    if isinstance(node, BinaryOpNode):
        lines.extend(_expression_tree(node.left, child_prefix, False))
        lines.extend(_expression_tree(node.right, child_prefix, True))

    return lines


@app.route('/parse-tree', methods=['POST'])
def parse_tree():
    """Generate parse tree for a single arithmetic expression."""
    try:
        if not request.json:
            return jsonify({'success': False, 'error': 'Request must be JSON'}), 400

        expression = request.json.get('expression', '').strip()
        if not expression:
            return jsonify({'success': False, 'error': 'Expression cannot be empty'}), 400

        ast = parse_expression(expression)
        if ast is None:
            return jsonify({'success': False, 'error': 'Invalid arithmetic expression'}), 400

        tree_lines = _expression_tree(ast)
        return jsonify({
            'success': True,
            'expression': expression,
            'tree': '\n'.join(tree_lines)
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'error': f'Parse tree generation failed: {str(e)}'}), 500


@app.route('/sample-code', methods=['GET'])
def sample_code():
    # Get rotating sample code for each language.
    language = request.args.get('language', 'java').lower()
    try:
        sample_index = int(request.args.get('index', 0))
    except ValueError:
        sample_index = 0

    samples = {
        'c': [
            {
                'name': 'Document Sample - Mixed C Optimizations',
                'code': '''#include <stdio.h>
int main() {
    int a = 10;
    int b = 20;

    // Constant Folding
    int c = 5 * 4 + 10 - 2;

    // Redundant Assignment
    int x = 0;
    x = 5;
    x = 5;

    // Dead Code
    int y = 100;
    if (0) {
        y = y + 10;
    }

    // Expression Simplification
    int z = a * 1 + 0;

    // More redundancy
    int k = (b + 0);
    printf("%d %d %d %d\n", c, x, z, k);
    return 0;
}
'''
            },
            {
                'name': 'C Constant Folding and Dead Code',
                'code': '''#include <stdio.h>
int main() {
    int marks = 40 + 50;
    int bonus = 10 * 2;
    int total = marks + bonus;

    if (0) {
        total = total + 100;
    }

    printf("%d\n", total);
    return 0;
}
'''
            },
            {
                'name': 'C Redundant Assignment Example',
                'code': '''#include <stdio.h>
int main() {
    int count = 0;
    count = 10;
    count = 10;

    int answer = 6 * 7;
    int finalValue = answer + 0;

    printf("%d %d\n", count, finalValue);
    return 0;
}
'''
            },
            {
                'name': 'C Loop and Algebraic Simplification',
                'code': '''#include <stdio.h>
int main() {
    int sum = 0;
    int limit = 5 + 5;

    for (int i = 0; i < 10; i++) {
        int stable = limit * 1;
        sum = sum + stable;
    }

    printf("%d\n", sum);
    return 0;
}
'''
            }
        ],
        'cpp': [
            {
                'name': 'Document Sample - Mixed C++ Optimizations',
                'code': '''#include <iostream>
using namespace std;
int main() {
    int a = 15;
    int b = 25;

    // Constant Folding
    int result = (10 + 20) * 2;

    // Redundant Assignments
    int x = 10;
    x = 20;
    x = 20;

    // Dead Code
    if (false) {
        cout << "This will never execute";
    }

    // Expression Simplification
    int y = a * 1;
    int z = b + 0;

    // Useless computation
    int temp = (a + b);
    temp = temp;
    cout << result << " " << x << " " << y << " " << z << endl;
    return 0;
}
'''
            },
            {
                'name': 'C++ Arithmetic Optimizations',
                'code': '''#include <iostream>
using namespace std;
int main() {
    int base = 12 * 5;
    int extra = 100 / 4;
    int total = base + extra;

    int unused = 500;
    cout << total << endl;
    return 0;
}
'''
            },
            {
                'name': 'C++ Dead Code and Redundant Assignment',
                'code': '''#include <iostream>
using namespace std;
int main() {
    int score = 0;
    score = 80;
    score = 80;

    if (false) {
        score = score + 20;
    }

    int printed = score + 0;
    cout << printed << endl;
    return 0;
}
'''
            },
            {
                'name': 'C++ Loop Style Sample',
                'code': '''#include <iostream>
using namespace std;
int main() {
    int total = 0;
    int value = 3 * 4;

    for (int i = 0; i < 5; i++) {
        int same = value * 1;
        total = total + same;
    }

    cout << total << endl;
    return 0;
}
'''
            }
        ],
        'java': [
            {
                'name': 'Document Sample - Mixed Java Optimizations',
                'code': '''public class InefficientCode {
    public static void main(String[] args) {
        int a = 8;
        int b = 12;

        // Constant Folding
        int res = (2 * 3) + (4 * 5);

        // Redundant Assignment
        int x = 0;
        x = 10;
        x = 10;

        // Dead Code
        if (false) {
            System.out.println("Unreachable code");
        }

        // Expression Simplification
        int y = a * 1 + 0;
        int z = b + 0;

        // More redundancy
        int temp = y;
        temp = temp;
        System.out.println(res + " " + x + " " + y + " " + z);
    }
}
'''
            },
            {
                'name': 'Java Constant Folding Sample',
                'code': '''public class MarksDemo {
    public static void main(String[] args) {
        int theory = 35 + 45;
        int practical = 10 * 2;
        int total = theory + practical;

        int unused = 99;
        System.out.println(total);
    }
}
'''
            },
            {
                'name': 'Java Redundant Assignment Sample',
                'code': '''public class ScoreDemo {
    public static void main(String[] args) {
        int score = 0;
        score = 75;
        score = 75;

        int finalScore = score + 0;
        System.out.println(finalScore);
    }
}
'''
            },
            {
                'name': 'Java Loop and Dead Code Sample',
                'code': '''public class LoopDemo {
    public static void main(String[] args) {
        int total = 0;
        int value = 6 * 3;

        for (int i = 0; i < 4; i++) {
            int stable = value * 1;
            total = total + stable;
        }

        if (false) {
            total = 0;
        }

        System.out.println(total);
    }
}
'''
            }
        ]
    }

    language_samples = samples.get(language, samples['java'])
    selected_index = sample_index % len(language_samples)
    selected_sample = language_samples[selected_index]

    return jsonify({
        'language': language,
        'sample_name': selected_sample['name'],
        'sample_index': selected_index,
        'sample_count': len(language_samples),
        'sample_code': selected_sample['code']
    }), 200


@app.errorhandler(404)
def not_found(error):
    """Handle 404 errors"""
    return jsonify({
        'success': False,
        'error': 'Endpoint not found'
    }), 404


@app.errorhandler(500)
def internal_error(error):
    """Handle 500 errors"""
    return jsonify({
        'success': False,
        'error': 'Internal server error'
    }), 500


if __name__ == '__main__':
    # Run Flask development server
    app.run(
        host='0.0.0.0',
        port=5001,
        debug=True,
        threaded=True
    )
