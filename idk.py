from pathlib import Path
from typing import Callable
import shutil
import zipfile
import datetime

MAIN_PATH = Path(__file__).parent
main_path = lambda: MAIN_PATH
ZIP_TEMP = MAIN_PATH / 'temps' / "zip"

def now(safe = False):
    strf = "%Y-%m-%d_%H.%M.%S" if safe else "%Y-%m-%d %H:%M:%S"
    return datetime.datetime.now().strftime(strf)

def log(level: str,data) -> None:
    print(f'{now()} | {level.upper()+' '*(8-len(level))} | {data}')

# def ask(*names) -> dict:
#     return {name: input(f'{now()} | INPUT    | 请输入 {name}: ') for name in names}

def unzip(zip: Path, path: Path | None = None) -> Path:
    if ZIP_TEMP.exists():
        shutil.rmtree(ZIP_TEMP)
    ZIP_TEMP.mkdir(parents=True,exist_ok=True)

    with zipfile.ZipFile(zip) as zf:
        zf.extractall(ZIP_TEMP)

    if path is None:
        return ZIP_TEMP

    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True,exist_ok=True)
    shutil.copytree(ZIP_TEMP, path, dirs_exist_ok=True)

    return path

def makezip(path: Path, zip: Path | None = None) -> Path:
    if ZIP_TEMP.exists():
        shutil.rmtree(ZIP_TEMP)
    ZIP_TEMP.mkdir(parents=True,exist_ok=True)

    tmp_zip = ZIP_TEMP / "zip.tmp"
    with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in path.rglob("*"):
            if f.is_file():
                zf.write(f, f.relative_to(path))
    if zip is None:
        return tmp_zip

    zip.parent.mkdir(parents=True,exist_ok=True)
    zip.unlink(missing_ok=True)
    tmp_zip.replace(zip)
    return zip

def choose_file(path: Path | None = None, default: Path | None = None, wait = False) -> Path:
    need_wait = wait
    if (path is None):
        if default is None:
            raise OSError
        default.mkdir(parents=True, exist_ok=True)
        files = tuple(sorted(default.iterdir(),reverse=True))
        if len(files) <= 0:
            raise OSError
        elif len(files) == 1:
            file = files[0]
            log('INFO',f'唯一可选文件（夹）: {file}')
        else:
            for i in range(len(files)):
                log('INFO',f'{i+1}: {files[i]}')
            file = files[int(input(f'{now()} | INPUT    | 请输入所选文件（夹）序号: '))-1]
            need_wait = False
    else:
        file = path
    if not file.exists():
        raise OSError

    result = f'{'选择' if path is None else '输入'}{'文件夹' if file.is_dir() else '文件'}: {file}'
    log('INFO', result)
    if need_wait:
        input(f'{now()} | INFO     | 请按回车以继续...')
    return file

def decorate_KeyboardInterrupt(func):
    def wrapper(*args,**kwargs):
        log('INFO',f'开始运行 {func.__name__}')
        o = None
        try:
            o = func(*args,**kwargs)
        except KeyboardInterrupt:
            print()
        log('INFO',f'{func.__name__} 返回值为 {o}')
        return o
    return wrapper

class easyrun:
    def __init__(self, first = None, decorator: Callable = lambda x: x) -> None:
        self.now = first
        self.decorator = decorator
    def run(self, func: Callable, *args, **kwargs):
        self.now = self.decorator(func)(self.now, *args, **kwargs)
        return self.now
    def runs(self, *funcs: Callable, last_only = True):
        o = tuple([self.now]+[self.run(func) for func in funcs])
        return o[-1] if last_only else o
    def fluent_run(self, func: Callable, *args, **kwargs):
        self.run(func, *args, **kwargs)
        return self.fluent_run


if __name__ == '__main__':
    raise RuntimeError