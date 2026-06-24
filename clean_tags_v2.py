
import re
import os

files = [
    r"e:\workplace\Python\tasksoftwareatv\templates\dashboard.html",
    r"e:\workplace\Python\tasksoftwareatv\templates\project.html",
    r"e:\workplace\Python\tasksoftwareatv\templates\tasks.html",
    r"e:\workplace\Python\tasksoftwareatv\templates\team.html",
    r"e:\workplace\Python\tasksoftwareatv\templates\todo.html"
]

def clean_file(fpath):
    if not os.path.exists(fpath):
        print(f"File not found: {fpath}")
        return

    with open(fpath, 'r', encoding='utf-8') as f:
        content = f.read()

    # Log original content hash or length
    print(f"Processing {fpath} ({len(content)} bytes)...")

    # 1. Fix Variable Tags {{ ... }} with newlines
    # We find ALL variable tags, and if they contain a newline, we consolidate.
    var_pattern = re.compile(r'\{\{(.*?)\}\}', re.DOTALL)
    
    def repl_var(m):
        inner = m.group(1)
        if '\n' in inner:
            # Replace format: {{ text }}
            clean_inner = re.sub(r'\s*\n\s*', ' ', inner).strip()
            # Collapse multiple spaces
            clean_inner = re.sub(r'\s+', ' ', clean_inner)
            return f"{{{{ {clean_inner} }}}}"
        return m.group(0)

    content_v1 = var_pattern.sub(repl_var, content)

    # 2. Fix Block Tags {% ... %} with newlines
    # We find ALL block tags, and if they contain a newline, we consolidate.
    block_pattern = re.compile(r'\{%(.*?)%\}', re.DOTALL)
    
    def repl_block(m):
        inner = m.group(1)
        if '\n' in inner:
            # Check if it's a comment or special tag? assumes standard usage.
            clean_inner = re.sub(r'\s*\n\s*', ' ', inner).strip()
            clean_inner = re.sub(r'\s+', ' ', clean_inner)
            return f"{{% {clean_inner} %}}"
        return m.group(0)

    content_v2 = block_pattern.sub(repl_block, content_v1)

    if content != content_v2:
        with open(fpath, 'w', encoding='utf-8') as f:
            f.write(content_v2)
        print(f"Fixed {fpath}")
    else:
        print(f"No changes for {fpath}")

for f in files:
    try:
        clean_file(f)
    except Exception as e:
        print(f"Error {f}: {e}")
