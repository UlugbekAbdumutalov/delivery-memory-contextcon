from importlib.metadata import distributions
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
notices=['THIRD-PARTY PYTHON LICENSE NOTICES\nCollected from the installed isolated virtual environment.']
table=['| Python package | Version | Declared license |','| --- | --- | --- |']
for dist in sorted(distributions(),key=lambda x:x.metadata['Name'].lower()):
    name=dist.metadata['Name']
    if name in ('pip','setuptools','ruff'):continue
    license=dist.metadata.get('License-Expression') or dist.metadata.get('License') or '; '.join(x for x in dist.metadata.get_all('Classifier',[]) if x.startswith('License ::')) or 'See installed package license'
    table.append(f"| {name} | {dist.version} | {license.splitlines()[0][:140].replace('|','/')} |")
    for file in dist.files or []:
        if '.dist-info' not in str(file):continue
        if not any(x in file.name.lower() for x in ('license','licence','copying','copyright')):continue
        path=dist.locate_file(file)
        if not path.is_file():continue
        try:text=path.read_text(encoding='utf-8',errors='replace')
        except OSError:continue
        notices.append(f"\n{'='*72}\n{name}@{dist.version} / {file.name}\n{'='*72}\n{text}\n")
(ROOT/'docs'/'THIRD_PARTY_PYTHON_NOTICES.txt').write_text('\n'.join(notices),encoding='utf-8')
(ROOT/'docs'/'python-license-table.md').write_text('\n'.join(table)+'\n',encoding='utf-8')
print('Collected installed Python dependency notices.')
