#!/usr/bin/env python3
import json
import re
import shutil
from zlib import error
import requests
import random
import tomli_w
from pathlib import Path
from idk import *
import time

TEMP_PATH = main_path() / 'temps' / "generalize"
TEMP_INDEX_PATH = TEMP_PATH / "modrinth.index.json"
TEMP_MODS_PATH = TEMP_PATH / "mods.toml"

def fetch_slugs(*project_id: str) -> dict[str,str]:
    api = f'https://api.modrinth.com/v2/projects?ids=["{'","'.join(project_id)}"]'
    for i in range(3):
        log('INFO',f'开始第 {i+1} 次尝试')
        try:
            response = requests.get(api,
                headers = {"User-Agent": f"{ 10**10 + random.randint(0,10**10-1) }@qq.com"},
                timeout = 120,
            ) # Modrinth 要求带联系方式的 UA
            data = json.loads(response.text)
            o = {project['id']:project['slug'] for project in data}
            fails = set(pid for pid in project_id if not pid in o)
            if fails:
                log('WARNING',f'第 {i+1} 次查询部分成功, 未找到 { len(fails) } 个模组的 slug: ')
            else:
                log('SUCCESS',f'第 {i+1} 次查询全部成功')
            return o
        except Exception as e:
            log('FAILURE',f'第 {i+1} 次查询失败: {e}')
    raise RuntimeError('Failed to fetch slugs')


def convert(index)-> dict:
    global slug_cache
    deps = index["dependencies"]
    # "dependencies": {
    #     "minecraft": "26.1.2",
    #     "fabric-loader": "0.19.5"
    # }
    loaders = {k for k in deps if k != "minecraft"}
    if len(loaders) == 1:
        loader = tuple(loaders)[0].replace("-loader", "").lower()
        log('INFO',f'加载器: {loader}')
    else:
        raise RuntimeError(f"应有且仅有一个加载器: {loaders}")
    buckets = ("mods/", "resourcepacks/", "shaderpacks/")
    entry_buckets = {b: set() for b in buckets}
    slug_buckets = {b: set() for b in buckets}
# "files": [
#     {
#         "path": "mods/appleskin.jar",
#         "downloads": [
#             "https://cdn.modrinth.com/data/EsAfCjCV/versions/zLlqqiTA/appleskin-fabric-mc26.1.2-3.0.10.jar"
#         ],
    errs = set()
    for entry in index["files"]:
        for p in buckets:
            if entry["path"].startswith(p):
                project_ids = frozenset(
                    re.findall(
                        r"://cdn.modrinth.com/data/([^/]+)/version",
                        ' '.join(entry["downloads"])
                    )
                )
                if project_ids:
                    entry_buckets[p].add( (entry["path"],project_ids) )
                else:
                    log('WARNING',f'无法找到模组 {entry["path"]} 的 project_id')
                    errs.add(entry["path"])
    # print(entry_buckets) 
    # {'mods/': {('mods/xaeroworldmap-fabric-26.3-1.47.2.jar', frozenset({'NcUtCpym'})), ('mods/minihud-fabric-26.3-0.41.2.jar', frozenset({'UMxybHE8'})),
    slug_cache_path = main_path() / "slug_cache.json"
    try:
        with open(slug_cache_path, 'r', encoding="utf-8") as slug_cache_file:
            slug_cache = json.load(slug_cache_file)
        log('INFO',f'成功读取 { len(slug_cache) } 条 slug 缓存')
    except Exception:
        slug_cache = dict()
        log('WARNING',f'读取 slug 缓存失败')

    infos = set()
    getting = set()
    for p in buckets:
        for info in entry_buckets[p]:
            infos.add(info)
    # print(infos)
    # {('mods/chat_heads-1.3.2-fabric-26.3.jar', frozenset({'Wb5oqrBJ'})), ('mods/[共享原理图] syncmatica-fabric-26.3-0.3.20.jar', frozenset({'bfneejKo'})),
    for info in infos:
        for project_id in info[1]:
            if not project_id in slug_cache:
                getting.add(project_id)
    log('INFO',f'共 { len(index["files"]) } 个模组, { '全部' if len(infos) == len(index["files"]) else f'其中 { len(infos) } 个' }有效')
    log('INFO',f'开始获取有效模组的 slug, {f'其中 { len(getting) } 条未' if getting else '全部'}命中缓存')
    if getting:
        log('INFO',f'尝试从 api 查询未命中缓存的模组 slug')
        new_slugs = fetch_slugs(*getting)
        slug_cache |= new_slugs
        try:
            with open(slug_cache_path, 'w', encoding="utf-8") as slug_cache_file:
                json.dump(slug_cache, slug_cache_file)
            log('INFO',f'成功更新 { len(new_slugs) } 条 slug 缓存')
        except Exception:
            log('WARNING','更新 slug 缓存失败')
    
    for p in buckets:
        for info in entry_buckets[p]:
            try:
                slugs = frozenset(slug_cache[project_id] for project_id in info[1])
                slug_buckets[p] |= slugs
                log('INFO',f'找到模组 {info[0]} 的 slug : {' '.join(slugs)}')
            except KeyError:
                log('WARNING',f'无法找到模组 {info[0]} ( project_id 为 {' '.join(info[1])} ) 的 slug')
                errs.add(info[0])
    # print(slug_buckets)
    # {'mods/': {'ixeris', 'placeholder-api', 'tweakermore', 

    if errs:
        log('WARNING',f"共 { len(infos) } 个模组, 失败 { len(errs) } 个")
        log('WARNING',"以下是失败模组列表, 请手动检查: ")
        for i in errs:
            log('INFO',i)
    else:
        log('SUCCESS',f"共 { len(infos) } 个模组, 全部获取成功")
    return {
        "minecraft": {
            "mod_loader": loader,
            "mods": sorted(slug_buckets["mods/"]),
            "resourcepacks": sorted(slug_buckets["resourcepacks/"]),
            "shaderpacks": sorted(slug_buckets["shaderpacks/"]),
        }
    }

def main(input_path: Path | None = None, generalized_path: Path | None = None, name: str = now(safe = True)) -> Path:
    mrpack = choose_file(input_path, main_path() / 'inputs', wait = True)

    unzip(mrpack,TEMP_PATH)
    with open(TEMP_INDEX_PATH, encoding="utf-8") as indexfile:
        index = json.load(indexfile)

    log('INFO', '开始从 Modrinth API 获取模组 slug')
    cfg = convert(index)

    TEMP_MODS_PATH.unlink(missing_ok=True)
    with open(TEMP_MODS_PATH, "wb") as modfile:
        tomli_w.dump(cfg, modfile)
    TEMP_INDEX_PATH.unlink(missing_ok=True)

    if generalized_path is None:
        output_folder = main_path() / "generalized" / name
    else:
        output_folder = generalized_path

    if output_folder.exists():
        shutil.rmtree(output_folder)
    output_folder.mkdir(parents=True,exist_ok=True)
    shutil.copytree(TEMP_PATH, output_folder, dirs_exist_ok=True)
    log('SUCCESS', f'输出文件夹: {output_folder}')
    return output_folder

if __name__ == '__main__':
    easyrun(decorator=decorate_KeyboardInterrupt).runs(main)