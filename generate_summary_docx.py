import os
from docx import Document

def create_project_summary():
    os.makedirs("docs", exist_ok=True)
    doc = Document()
    
    # Title
    doc.add_heading('Snap Project Architecture & Summary', level=0)
    doc.add_paragraph('This document provides an engineering summary of the Snap desktop AI coworker and assistant workspace.')
    
    # Section 1: Tech Stack
    doc.add_heading('1. Technology Stack', level=1)
    p = doc.add_paragraph()
    p.add_run('• Backend & Core: ').bold = True
    p.add_run('Python, FastAPI / Flask backend (`backend/server.py`), Agent orchestration (`agent.py`, `app.py`).\n')
    p.add_run('• Desktop UI: ').bold = True
    p.add_run('Node / TypeScript, Rust / Tauri (`desktop/`, `run_iniya_desktop.bat`).\n')
    p.add_run('• AI & Providers: ').bold = True
    p.add_run('Ollama provider integration (`ai/ollama_provider.py`), Memory graph, MCP registry.\n')
    p.add_run('• Database & Storage: ').bold = True
    p.add_run('SQLite (`database/db.py`).')
    
    # Section 2: Key Components
    doc.add_heading('2. Key Components & Entrypoints', level=1)
    table = doc.add_table(rows=1, cols=2)
    hdr_cells = table.rows[0].cells
    hdr_cells[0].text = 'Component / File'
    hdr_cells[1].text = 'Description'
    
    components = [
        ('app.py', 'Main application orchestrator connecting AI and database.'),
        ('agent.py', 'Core agent logic and MyCloudAgent integration.'),
        ('backend/server.py', 'Backend server endpoint for desktop and web services.'),
        ('iniya_desktop.py', 'Desktop wrapper and runner script.'),
        ('core/coworker.py', 'Coworker personality and execution loop.'),
        ('core/memory_graph.py', 'Graph-based memory and context storage.')
    ]
    
    for comp, desc in components:
        row_cells = table.add_row().cells
        row_cells[0].text = comp
        row_cells[1].text = desc
        
    # Section 3: Summary
    doc.add_heading('3. Workspace Status', level=1)
    doc.add_paragraph('The project is fully structured with dual Python backend capabilities and Tauri/Node desktop interfaces, designed to run as an autonomous AI coworker named INIYA.')
    
    output_path = "docs/project_summary.docx"
    doc.save(output_path)
    print(f"Successfully generated summary at {output_path}")

if __name__ == '__main__':
    create_project_summary()
