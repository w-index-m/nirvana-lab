"""課題(scenarios/*.yaml)の読み込み。topology: <名前> で scenarios/topologies/<名前>.yaml を下敷きにする"""
import glob
import os

import yaml

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scenarios')
REQUIRED = ('id', 'ticket', 'devices', 'base', 'inject', 'verify', 'golden')


def load(name_or_path):
    path = name_or_path if os.path.sep in name_or_path or name_or_path.endswith('.yaml') \
        else os.path.join(HERE, f'{name_or_path}.yaml')
    with open(path, encoding='utf-8') as f:
        sc = yaml.safe_load(f)
    if sc.get('topology'):
        with open(os.path.join(HERE, 'topologies', f"{sc['topology']}.yaml"), encoding='utf-8') as f:
            topo = yaml.safe_load(f)
        for k, v in topo.items():
            sc.setdefault(k, v)
    missing = [k for k in REQUIRED if k not in sc]
    if missing:
        raise ValueError(f'{path}: {", ".join(missing)} がありません')
    labels = [d['label'] for d in sc['devices']]
    for k in ('base', 'inject', 'golden'):
        bad = set(sc.get(k) or {}) - set(labels)
        if bad:
            raise ValueError(f'{path}: {k} に無い装置 {sorted(bad)}')
    sc['_labels'] = labels
    sc['_path'] = path
    return sc


def all_ids():
    return sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(HERE, '*.yaml')))
