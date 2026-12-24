"""Apply only the upstream delta, never its built files or workflow definitions."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

UPSTREAM = 'https://github.com/baibai-git/ST-BaiBai-image.git'
HOME = 'https://github.com/TerriaLynnn/ST-BaiBai-Image-enhanced'
BASE = Path('.github/upstream-base')


def git(*args, data=None):
    return subprocess.run(['git', *args], input=data, stdout=subprocess.PIPE, check=True).stdout


def output(key, value):
    print(f'{key}={value}', flush=True)
    if 'GITHUB_OUTPUT' in os.environ:
        with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
            print(f'{key}={value}', file=out)


def version(value):
    if not re.fullmatch(r'\d+\.\d+\.\d+', value):
        raise ValueError('需要人工检查版本格式: ' + value)
    return tuple(map(int, value.split('.')))


def prepare(expected=None):
    base = BASE.read_text().strip()
    if not re.fullmatch('[0-9a-f]{40}', base):
        raise ValueError('无效的同步基线')
    git('fetch', '--no-tags', UPSTREAM, 'refs/heads/main')
    tip = git('rev-parse', 'FETCH_HEAD').decode().strip()
    output('tip', tip)
    if expected and expected != tip:
        raise ValueError('测试期间上游发生变化，停止发布')
    if base == tip:
        print('已同步到最新提交')
        return
    git('merge-base', '--is-ancestor', base, tip)
    manifest = json.loads(git('show', tip + ':manifest.json'))
    current = json.loads(Path('manifest.json').read_text())
    if version(manifest['version']) < version(current['version']):
        raise ValueError('上游版本低于增强版，需要人工确认')
    names = git('diff', '--no-renames', '--name-only', '-z', base, tip).decode().split('\0')
    for name in filter(None, names):
        if not (name.startswith(('src/', 'dist/', 'scripts/')) or name in {
            'package.json', 'pnpm-lock.yaml', 'manifest.json', 'tsconfig.json', 'vite.config.ts',
            'README.md', 'PUBLIC_API.md', 'architecture.md', 'DESIGN.md', '.gitignore', 'LICENSE'
        }):
            raise ValueError('需要人工检查新增路径: ' + name)
    # The upstream build is discarded. Merge the homepage separately from adjacent version fields.
    patch = git('diff', '--no-renames', '--binary', base, tip, '--', '.', ':(exclude)dist', ':(exclude)manifest.json')
    if patch:
        git('apply', '--3way', '--index', '--whitespace=nowarn', data=patch)
    old = json.loads(git('show', base + ':manifest.json'))
    old['homePage'] = HOME
    if current != old:
        raise ValueError('增强版 manifest 有独立修改，需要人工合并')
    manifest['homePage'] = HOME
    if manifest['version'] != json.loads(Path('package.json').read_text())['version'] or manifest['js'] != 'dist/index.js?ver=' + manifest['version']:
        raise ValueError('上游版本号或入口不一致')
    Path('manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    BASE.write_text(tip + '\n')
    git('add', '--', str(BASE), 'manifest.json')
    for row in git('ls-files', '-s', '-z').split(b'\0'):
        if row and not row.startswith((b'100644 ', b'100755 ')):
            raise ValueError('不允许引入链接或子模块')
    panels = 'src/pages/backend/panels/'
    for path, marker in {
        'src/update.ts': 'TerriaLynnn/ST-BaiBai-Image-enhanced/main/manifest.json',
        'src/floor/Card.vue': 'saveCurrentAsCover()',
        'src/state/settings.ts': 'builtinArtistPreviews: Object.fromEntries',
        'src/components/BbiSelect.vue': 'window.visualViewport?.addEventListener',
        panels + 'NaiPanel.vue': 'return !expandedGroups.value.has(key)',
        panels + 'NaiArtistLibrary.vue': 'useArtistNavigation(',
        panels + 'NaiArtistPicker.vue': 'useArtistNavigation(',
        'src/components/artistNavigation.test.ts': 'repositions instead of closing',
        'src/backends/naiArtistPreview.test.ts': 'artist covers',
    }.items():
        if marker not in Path(path).read_text():
            raise ValueError('增强功能需要人工复核: ' + path)
    output('changed', 'true')


if __name__ == '__main__':
    prepare(*sys.argv[1:])
