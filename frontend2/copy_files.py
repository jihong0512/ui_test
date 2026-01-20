#!/usr/bin/env python3
"""批量复制文件并更新样式"""
import shutil
import os

base_dir = '/Users/jihongqing/new_ai_workspace/uitest'
source_dir = os.path.join(base_dir, 'frontend/src/pages')
target_dir = os.path.join(base_dir, 'frontend2/src/pages')

files_to_copy = ['TestCases.tsx', 'TestTasks.tsx', 'TestReports.tsx']

for filename in files_to_copy:
    source = os.path.join(source_dir, filename)
    target = os.path.join(target_dir, filename)
    if os.path.exists(source):
        shutil.copy2(source, target)
        print(f'✅ Copied {filename}')
    else:
        print(f'❌ File not found: {source}')

print('All files copied successfully!')

