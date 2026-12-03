import hashlib
import http.server
import os
import re
import shutil
import subprocess
import sys
from functools import partial
from pathlib import Path

src = Path('src')
scenes = Path('src/scenes')
md_output = Path('out/md_fixed')
site_output = Path('out/site')
link_pattern = re.compile(r'\[([^\]]*)\]\(([^)]*?)([^/)]+)\.md\)')

scene_map = {}
palette_map = {}


def build(obfuscate=False):
    shutil.rmtree('out', ignore_errors=True)
    md_output.mkdir(parents=True)
    site_output.mkdir(parents=True)
    for s in scenes.rglob('*.md'):
        basename = os.path.basename(s)
        if basename == 'index.md' or basename == 'preface.md' or not obfuscate:
            scene_map[basename] = basename
        else:
            hash = hashlib.sha256(basename.encode('utf-8')).hexdigest()[:6]
            scene_map[basename] = hash
        palette_map[Path(scene_map[basename]).stem] = s.parent.name

    assert len(scene_map) == len(set(scene_map.values())), 'no way'

    for s in scenes.rglob('*.md'):
        content = s.read_text(encoding='utf-8')

        def replace_link(m):
            link_text, name = m.group(1), m.group(3)
            basename = f'{name}.md'
            if basename in scene_map:
                target = Path(scene_map[basename]).stem
                return f'[{link_text}](/{target}/)'
            return m.group(0)

        new_content = link_pattern.sub(replace_link, content)

        basename = os.path.basename(s)
        out_path = md_output / scene_map[basename]
        out_path = out_path.with_suffix('.md')
        out_path.write_text(new_content, encoding='utf-8')

    for md_file in md_output.glob('*.md'):
        md_name = md_file.relative_to(md_output).with_suffix('')
        palette = palette_map[md_name.name]
        if not Path(f'src/palettes/{palette}.yaml').is_file():
            palette = 'main'

        if md_name.name == 'index':
            output_file = site_output / md_name.with_suffix('.html')
        else:
            output_file = site_output / md_name / 'index.html'

        output_file.parent.mkdir(parents=True, exist_ok=True)

        subprocess.run(
            [
                'pandoc',
                str(md_file),
                '-s',
                '-o',
                str(output_file),
                '--from=markdown+markdown_attribute',
                '--template=src/template.html',
                f'--metadata-file=src/palettes/{palette}.yaml',
            ],
            check=True,
        )

    shutil.copy2(src / 'style.css', site_output / 'style.css')
    shutil.copytree(src / 'fonts', site_output / 'fonts', dirs_exist_ok=True)


def serve():
    Handler = partial(
        http.server.SimpleHTTPRequestHandler, directory=site_output
    )

    with http.server.ThreadingHTTPServer(('', 8000), Handler) as httpd:
        print('Serving at port 8000')
        httpd.serve_forever()


if __name__ == '__main__':
    if '-o' in sys.argv:
        build(obfuscate=True)
    else:
        build()

    if 'serve' in sys.argv:
        serve()
