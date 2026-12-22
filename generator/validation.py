"""Diagnose markup that can survive Markdown conversion unnoticed."""
import html
import json
from pathlib import Path
import re
import subprocess


MATH = re.compile(
    r'<span class="math">\\\((.*?)\\\)</span>|<div class="math">\\\[(.*?)\\\]</div>',
    re.DOTALL,
)
EQUATION = re.compile(r'{%\s*(equation|eq)\s*%}(.*?){%\s*end\1\s*%}', re.DOTALL)
CODE = re.compile(r'<(pre|code|script|style)\b[^>]*>.*?</\1>', re.DOTALL | re.I)


def validate_katex(posts):
    """Batch the expensive rendering check so Node starts only once."""
    data = {p.filepath.name: list(formulas(p.html_content)) for p in posts}
    script = Path(__file__).with_name('validate_math.cjs')
    try:
        result = subprocess.run(['node', str(script)], input=json.dumps(data), encoding='utf8')
    except FileNotFoundError:
        raise SystemExit("Install Node.js and run npm install before using --validate.")
    if result.returncode:
        raise SystemExit("KaTeX validation failed. See diagnostics above.")


def formulas(body):
    for match in MATH.finditer(body):
        display = match[2] is not None
        yield html.unescape(match[2] if display else match[1]), display


def validate_post(source, body):
    """Yield diagnostics for a post before adding the page template."""
    rendered = list(formulas(body))
    # A literal dollar can shift every subsequent equation boundary.
    inline = iter(tex.strip() for tex, display in rendered if not display)
    for match in EQUATION.finditer(source):
        if match[2].strip() not in inline:
            yield f"Equation missing or altered by Markdown: {match[2][:80]}"
            break

    for i, (tex, _) in enumerate(rendered, 1):
        if re.search(r'&(?:amp|lt|gt|nbsp);|</?(?:strong|em|a|p|br|div|span|img)\b[^<>]*>|\n\s*\n', tex):
            yield f"HTML or paragraph break in formula {i}: {tex[:80]}"
        if re.search(r'[א-ת]{2,}', re.sub(r'\\text\{[^{}]*\}', '', tex)):
            yield f"Possible prose inside formula {i}: {tex[:80]}"
        if re.search(r'(?<!\\)%', tex):
            yield f"Unescaped % in formula {i}: {tex[:80]}"

    if any(MATH.search(m[0]) for m in CODE.finditer(body)):
        yield "Math delimiters inside code or a script"
    prose = MATH.sub(' ', body)
    if '```' in prose:
        yield "Unconverted code fence"
    prose = CODE.sub(' ', prose)
    if '$' in prose:
        yield "Unpaired dollar sign in prose (use &#36; for a literal dollar)"
    prose = html.unescape(prose)
    for match in re.finditer(r'{%\s*\w+|<\\pre>|\\text(?:quotedbl\w*|backslash)|~~~MATHBLOCK', prose):
        yield f"Unconverted markup: {match[0]}"
    # Restrict spacing suggestions to simple Hebrew phrases.
    for match in re.finditer(r'(?<![\w"])[ובכלמהש]{0,2}"[א-ת]{2,}(?: [א-ת]{2,}){0,3}"[א-ת]{2,}', prose):
        if 'תנ"כ' not in match[0] and 'חדו"א' not in match[0]:
            yield f"Possible missing space after closing quote: {match[0]}"
