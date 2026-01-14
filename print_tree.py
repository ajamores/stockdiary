import os

exclude = {"venv", ".venv", "__pycache__", ".git"}
keep_ext = (".py", ".html", ".css", ".js", ".json", ".txt", ".md", ".env")

for root, dirs, files in os.walk(".", topdown=True):
    dirs[:] = [d for d in dirs if d not in exclude]
    files = [f for f in files if f.endswith(keep_ext)]

    level = root.count(os.sep)
    indent = "    " * level
    print(f"{indent}{os.path.basename(root)}/")

    for f in files:
        print(f"{indent}    {f}")
