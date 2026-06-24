
import os
import django
from django.conf import settings
from django.template import Template, Context, Engine

# Configure minimal Django settings
if not settings.configured:
    settings.configure(
        TEMPLATES=[{
            'BACKEND': 'django.template.backends.django.DjangoTemplates',
            'DIRS': [r'e:\workplace\Python\tasksoftwareatv\templates'],
            'APP_DIRS': True,
        }],
        INSTALLED_APPS=[
            'django.contrib.auth',
            'django.contrib.contenttypes',
            'team',
            'project',
            'tasks',
            'todo',
        ]
    )
    django.setup()

def test_render(template_path, context_data):
    try:
        with open(template_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Create a template object
        template = Template(content)
        context = Context(context_data)
        rendered = template.render(context)
        
        # Check for specific unrendered tags
        issues = []
        if "{{ todo_todos.count }}" in rendered:
            issues.append("todo_todos.count tag not rendered")
        if "{{ project.manager_name" in rendered:
            issues.append("project.manager_name tag not rendered")
            
        if issues:
            print(f"Issues found in {template_path}:")
            for issue in issues:
                print(f"  - {issue}")
        else:
            print(f"{template_path} rendered cleanly (tags processed).")
            
    except Exception as e:
        print(f"Error rendering {template_path}: {e}")

# Test context
ctx = {
    'todo_todos': ['a', 'b'],
    'project': {'manager_name': 'Test Manager', 'status': 'Planning'},
    'task': {'get_categories_display': 'Cat1'},
    'member': {'designation': 'Dev'},
}

print("Testing todo.html...")
test_render(r'e:\workplace\Python\tasksoftwareatv\templates\todo.html', ctx)

print("\nTesting project.html...")
test_render(r'e:\workplace\Python\tasksoftwareatv\templates\project.html', ctx)
