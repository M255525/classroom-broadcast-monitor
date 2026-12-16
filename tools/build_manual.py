# 組合 manual.html：manual_body.html＋創作者區塊（從同作者工具 shop-monthly-checkup 的手冊擷取 <div class="mk-creator">）
# 用法：python tools/build_manual.py <含 mk-creator 的 manual.html 路徑>
import os, re, sys
here = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, 'creator_block.html')
tpl = open(src, encoding='utf-8').read()
i = tpl.index('<div class="mk-creator">')
depth = 0
for m in re.finditer(r'<div\b|</div>', tpl[i:]):
    depth += -1 if m.group() == '</div>' else 1
    if depth == 0:
        block = tpl[i:i + m.end()]
        break
open(os.path.join(here, 'creator_block.html'), 'w', encoding='utf-8', newline='\n').write(block)
body = open(os.path.join(here, 'manual_body.html'), encoding='utf-8').read()
open(os.path.join(here, '..', 'manual.html'), 'w', encoding='utf-8', newline='\n').write(body.replace('{{CREATOR}}', block))
print('creator block', len(block))
