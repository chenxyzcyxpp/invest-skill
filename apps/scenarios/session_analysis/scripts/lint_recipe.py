#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Authors: Warwick
"""
lint_recipe.py — session_analysis 时段配方的静态校验
=============================================================
校验 `recipes/session_map.yaml` 的 4 条硬规则（配方文件头「设计纪律 4」）：

  R1  skill_id 真实存在：每个 step 的 skill_id 必须能在 skills/<category>/<skill_id>/ 找到
      且该目录有 manifest.yaml（否则 = 已下架/写错名，Agent 跑的时候必然失败）；
  R2  card_type 有映射：两层判定——(a) 该 skill 在 presentation/SKILL.md「## 3. 卡型总表」
      有登记行；(b) 该 card_type 在「## 4. 逐卡型模板」标题里出现过的枚举中
      （底部信号 card_type=bottom_signal 走独立 SignalCard，不在 4.x 模板内，
       列在 KNOWN_EXTRA_CARD_TYPES 里视为已登记）；
  R3  序号连续：每个时段的 steps.order 必须是 1..N 不跳号、不重复
      （否则章节号「一、二、三」会错位）；
  R4  依赖指向真实步骤：depends_on 必须指向同时段内**存在**的 skill_id；
      inputs.from_step 必须是同时段内存在的 order；
      condition 里引用的 from_step 同理。

顺带检查（不阻断，只警告）：
  W1  report_sections 为空（报告没有章节名可填）。注意 report_sections 与 steps 条数
      不要求一一对应（盘前 6 步并 5 节、午盘 2 步含汇总节共 3 节均正常）；
  W3  step 有 `params` 但 skill manifest 的入参声明里没有该参数（参数名拼错，上游会忽略）。

用法：
  python3 scripts/lint_recipe.py                    # 校验默认配方
  python3 scripts/lint_recipe.py --recipe <path>    # 校验指定配方
  python3 scripts/lint_recipe.py --json             # 机器可读结果
退出码：0 = 全部通过；1 = 有 ERROR（W 警告不阻断）。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

try:
    import yaml
except ImportError:  # pragma: no cover
    print('需要 PyYAML（pip install pyyaml）', file=sys.stderr)
    sys.exit(2)


# ── 仓库根定位 ────────────────────────────────────────────────────────────────
def find_repo_root(start: Optional[str] = None) -> str:
    """从脚本所在位置向上找含 presentation/SKILL.md 与 skills/ 的目录。"""
    here = os.path.abspath(start or os.path.dirname(os.path.abspath(__file__)))
    cur = here
    for _ in range(8):
        if os.path.isfile(os.path.join(cur, 'presentation', 'SKILL.md')) and os.path.isdir(
            os.path.join(cur, 'skills')
        ):
            return cur
        nxt = os.path.dirname(cur)
        if nxt == cur:
            break
        cur = nxt
    raise SystemExit('找不到仓库根（需含 presentation/SKILL.md 与 skills/）')


# ── 取数 ──────────────────────────────────────────────────────────────────────
def load_recipe(path: str) -> Dict[str, Any]:
    with open(path, encoding='utf-8') as f:
        return yaml.safe_load(f) or {}


def index_skills(root: str) -> Dict[str, str]:
    """skill_id -> manifest.yaml 路径（缺 manifest 的也收录，值为空串）。"""
    out: Dict[str, str] = {}
    skills_dir = os.path.join(root, 'skills')
    for cat in sorted(os.listdir(skills_dir)):
        cat_dir = os.path.join(skills_dir, cat)
        if not os.path.isdir(cat_dir) or cat.startswith('__'):
            continue
        for sid in sorted(os.listdir(cat_dir)):
            d = os.path.join(cat_dir, sid)
            if not os.path.isdir(d) or sid.startswith('__'):
                continue
            mf = os.path.join(d, 'manifest.yaml')
            out[sid] = mf if os.path.isfile(mf) else ''
    return out


def card_type_map(root: str) -> List[Dict[str, str]]:
    """解析 presentation/SKILL.md 的「## 3. 卡型总表」为行字典列表。

    表列：| # | 上游技能 | 卡型 | 默认 tier | 主图 | 触发场景 | 时效 |
    我们主要用「上游技能」列（判断 card_type<->skill 是否登记）。
    注：表里写的是「上游技能」名（= 我们的 skill_id），不是 card_type 文本。
    """
    p = os.path.join(root, 'presentation', 'SKILL.md')
    s = open(p, encoding='utf-8').read()
    i = s.find('## 3. 卡型总表')
    if i < 0:
        return []
    j = s.find('\n## ', i + 1)
    seg = s[i:j if j > 0 else len(s)]
    rows: List[Dict[str, str]] = []
    for line in seg.splitlines():
        line = line.strip()
        if not line.startswith('|') or re.match(r'^\|[\s\-:|]+\|$', line):
            continue
        cells = [c.strip() for c in line.strip('|').split('|')]
        if len(cells) < 3 or cells[0] in ('#', ''):
            continue
        rows.append({'#': cells[0], 'skill': cells[1], 'card_title': cells[2]})
    return rows


def card_types_in_presentation(root: str) -> set:
    """presentation 里被登记过的卡型 skill 集合（上游技能列）。"""
    return {r['skill'] for r in card_type_map(root)}


def card_type_enum(root: str) -> set:
    """presentation 第 4 节「逐卡型模板」标题里的 card_type 枚举（→ `xxx` 反引号值）。

    注意：底部信号卡（a_share_bottom_monitor）的 SignalCard 不走本节模板（第 20 行说明
    「沿用本层既有话术与渲染口径」），其 card_type=bottom_signal 是已登记合法值，单列在
    KNOWN_EXTRA_CARD_TYPES 里，避免误报。
    """
    p = os.path.join(root, 'presentation', 'SKILL.md')
    s = open(p, encoding='utf-8').read()
    return set(re.findall(r'### 4\.\d+.*?→\s*`([a-z_0-9]+)`', s))


# 已登记但不在 presentation 第 4 节模板里的合法 card_type（各自有独立说明）
KNOWN_EXTRA_CARD_TYPES = {
    'bottom_signal': 'a_share_bottom_monitor 的 SignalCard，presentation 第 20 行说明其沿用既有话术与渲染口径，不走 4.x 模板',
}


def manifest_params(root: str, skill_id: str, skills_index: Dict[str, str]) -> List[str]:
    """读某个 skill manifest 的入参声明（若有）。返回名字列表。"""
    mf = skills_index.get(skill_id) or ''
    if not mf or not os.path.isfile(mf):
        return []
    try:
        d = yaml.safe_load(open(mf, encoding='utf-8')) or {}
    except Exception:
        return []
    names: List[str] = []
    for key in ('inputs', 'input', 'params', 'parameters'):
        v = d.get(key)
        if isinstance(v, dict):
            for k in v.keys():
                names.append(str(k))
        elif isinstance(v, list):
            for it in v:
                if isinstance(it, dict):
                    for kk in ('name', 'key', 'id'):
                        if it.get(kk):
                            names.append(str(it[kk]))
                elif isinstance(it, str):
                    names.append(it)
    return names


# ── 核心校验 ──────────────────────────────────────────────────────────────────
def lint(recipe_path: str, root: str) -> Tuple[List[str], List[str], int]:
    """返回 (errors, warnings, steps_total)。"""
    errs: List[str] = []
    warns: List[str] = []
    recipe = load_recipe(recipe_path)
    sessions = recipe.get('sessions') or {}
    skills_index = index_skills(root)
    ctypes = card_types_in_presentation(root)
    ct_enum = card_type_enum(root)

    if not sessions:
        errs.append('R0 配方没有任何 sessions')
        return errs, warns, 0

    policies = recipe.get('policies') or {}
    total_steps = 0

    for sname, sbody in sessions.items():
        steps = sbody.get('steps') or []
        total_steps += len(steps)
        # R3 序号连续
        orders = [st.get('order') for st in steps]
        if any(o is None for o in orders):
            errs.append(f'R3 [{sname}] 存在缺少 order 的 step: {orders}')
        else:
            expect = list(range(1, len(steps) + 1))
            if orders != expect:
                errs.append(f'R3 [{sname}] order 不连续/重复: {orders}，期望 {expect}')

        if sbody.get('as_of_policy') and sbody['as_of_policy'] not in policies:
            errs.append(f'R0 [{sname}] as_of_policy「{sbody["as_of_policy"]}」未在 policies 定义')

        # R1 skill 存在 | R2 card_type 有映射 | R4 依赖指向
        for st in steps:
            o = st.get('order')
            sid = st.get('skill_id')
            tag = f'[{sname}#{o}]'

            if not sid or sid not in skills_index:
                errs.append(f'R1 {tag} skill_id「{sid}」未在 skills/ 找到（目录或 manifest 缺失）')
            elif not skills_index[sid]:
                errs.append(f'R1 {tag} skill_id「{sid}」目录存在但缺 manifest.yaml')

            ct = st.get('card_type')
            if not ct:
                errs.append(f'R2 {tag} 缺 card_type')
            else:
                # 两层判定：
                #   (a) 该 skill 在 presentation「卡型总表」有登记行；
                #   (b) 该 card_type 在 presentation 第 4 节模板枚举里（或属已知特例）。
                skill_ok = sid in ctypes
                ct_ok = ct in ct_enum or ct in KNOWN_EXTRA_CARD_TYPES
                if not skill_ok:
                    errs.append(
                        f'R2 {tag} skill「{sid}」不在 presentation/SKILL.md「卡型总表」，'
                        f'card_type「{ct}」无映射，先在 presentation 补映射'
                    )
                elif not ct_ok:
                    errs.append(
                        f'R2 {tag} card_type「{ct}」不在 presentation 第 4 节卡型枚举里'
                        f'（{sorted(ct_enum)}），先在 presentation 补模板/枚举'
                    )

            dep = st.get('depends_on')
            if dep is not None:
                sids = {x.get('skill_id') for x in steps}
                deps = dep if isinstance(dep, list) else [dep]
                for d in deps:
                    if d not in sids:
                        errs.append(f'R4 {tag} depends_on「{d}」不在同时段 skill_id「{sid}」清单中? 指向不存在步骤')

            inputs = st.get('inputs')
            if isinstance(inputs, dict) and inputs.get('from_step') is not None:
                fs = inputs['from_step']
                order_ids = {x.get('order') for x in steps}
                if fs not in order_ids:
                    errs.append(f'R4 {tag} inputs.from_step={fs} 不是同时段存在的 order（本段 orders={sorted([x.get("order") for x in steps])}）')

            cond = st.get('condition')
            if cond:
                m = re.search(r'from_step:\s*(\d+)', str(cond))
                if m:
                    order_ids = {x.get('order') for x in steps}
                    if int(m.group(1)) not in order_ids:
                        errs.append(
                            f'R4 {tag} condition 引用 from_step={m.group(1)} 不是同时段存在的 order'
                        )

            # W3 params 参数名是否在 skill manifest 声明里
            params = st.get('params')
            if isinstance(params, dict) and sid in skills_index:
                declared = manifest_params(root, sid, skills_index)
                if declared:
                    for pk in params.keys():
                        if pk not in declared:
                            warns.append(
                                f'W3 {tag} params.{pk} 未在 skill「{sid}」manifest 入参声明中（{declared}）'
                            )

        # W1 report_sections 不应为空（为空则报告没有章节可填）
        # 注意：report_sections 与 steps 条数不要求一一对应（盘前 6 步并 5 节、午盘 2 步含汇总节 3 节均正常）
        rs = sbody.get('report_sections') or []
        if not rs:
            warns.append(f'W1 [{sname}] report_sections 为空（报告没有章节名可填）')

    return errs, warns, total_steps


# ── CLI ───────────────────────────────────────────────────────────────────────
def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description='校验 session_analysis 时段配方')
    ap.add_argument(
        '--recipe',
        default=None,
        help='配方路径（默认 apps/scenarios/session_analysis/recipes/session_map.yaml）',
    )
    ap.add_argument('--json', action='store_true', help='输出 JSON')
    args = ap.parse_args(argv)

    root = find_repo_root()
    recipe = args.recipe or os.path.join(
        root, 'apps', 'scenarios', 'session_analysis', 'recipes', 'session_map.yaml'
    )
    if not os.path.isfile(recipe):
        msg = f'配方文件不存在：{recipe}'
        if args.json:
            print(json.dumps({'recipe': recipe, 'error': msg}, ensure_ascii=False))
        else:
            print(f'✗ {msg}')
        return 1

    errs, warns, n = lint(recipe, root)

    if args.json:
        print(
            json.dumps(
                {'recipe': recipe, 'steps': n, 'errors': errs, 'warnings': warns},
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0 if not errs else 1

    print(f'配方：{recipe}')
    print(f'steps 总数：{n}')
    if errs:
        print(f'\n✗ ERROR {len(errs)} 条：')
        for e in errs:
            print('  -', e)
    else:
        print('\n✓ ERROR 0 条（R1 skill 存在 / R2 卡型有映射 / R3 序号连续 / R4 依赖指向）')
    if warns:
        print(f'\n⚠ WARN {len(warns)} 条：')
        for w in warns:
            print('  -', w)
    return 0 if not errs else 1


if __name__ == '__main__':
    sys.exit(main())
