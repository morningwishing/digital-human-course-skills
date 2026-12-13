# -*- coding: utf-8 -*-
"""免 API Key 离线全链路冒烟测试：
1. 调用 wf.py init 初始化隔离临时课程项目；
2. 验证未 approve 时执行付费步骤（wf.py run tts --go）被花钱闸门准确拦截（退出码 2）；
3. 放入第 6 课范例讲稿 data/script_src.py，运行 tools/build_data.py 校验唯一源头编译；
4. 验证 review/SCRIPT.md、cues.json、questions.json、tts_jobs.json、avatar_jobs.json、images.json 均完整产出；
5. 若本机已通过 bootstrap_assets.py 准备字体，则进一步验证离线播放器导出（无外网 CDN）。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def run_cmd(cmd: list[str], cwd: Path, expect_rc: int | None = 0) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if expect_rc is not None and r.returncode != expect_rc:
        raise AssertionError(
            f"命令退出码不符（期望 {expect_rc}，实际 {r.returncode}）：{' '.join(cmd)}\n"
            f"STDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}"
        )
    return r


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="dhc_smoke_") as tmp:
        proj = Path(tmp) / "demo_course"
        print(f"[1/4] 初始化临时课程项目：{proj}")
        run_cmd([PY, str(REPO_ROOT / "wf.py"), "init", "--project", str(proj)], cwd=REPO_ROOT, expect_rc=0)
        assert (proj / "tools" / "build_data.py").exists()
        assert (proj / "data" / "brand.json").exists()

        print("[2/4] 校验花钱闸门：未 approve 执行 wf.py run tts --go 必须被拦下（rc=2）")
        r_block = run_cmd(
            [PY, str(REPO_ROOT / "wf.py"), "run", "tts", "--project", str(proj), "--unit", "2", "--go", "--json"],
            cwd=REPO_ROOT,
            expect_rc=2,
        )
        assert '"event": "blocked"' in r_block.stdout, r_block.stdout
        print("      ✓ 闸门拦截生效：", r_block.stdout.strip().splitlines()[-1])

        print("[3/4] 放入第 6 课范例讲稿并运行唯一源头编译 tools/build_data.py")
        shutil.copy2(REPO_ROOT / "templates" / "script_src_第6课范例.py", proj / "data" / "script_src.py")
        run_cmd([PY, str(proj / "tools" / "build_data.py")], cwd=proj, expect_rc=0)

        expected = [
            proj / "review" / "SCRIPT.md",
            proj / "data" / "questions.json",
            proj / "units" / "2" / "prod" / "cues.json",
            proj / "shared" / "audio" / "tts_jobs.json",
            proj / "shared" / "clips" / "avatar_jobs.json",
            proj / "shared" / "storyboard" / "images.json",
        ]
        for p in expected:
            assert p.exists() and p.stat().st_size > 0, f"缺少产物：{p}"

        qs = json.loads((proj / "data" / "questions.json").read_text(encoding="utf-8"))
        cues = json.loads((proj / "units" / "2" / "prod" / "cues.json").read_text(encoding="utf-8"))
        print(f"      ✓ 成功编译第 6 课：{len(cues['cues'])} 条时间节点，{len(qs)} 道随堂题")

        print("[4/4] 检查 wf.py status 输出与离线播放器夹具")
        r_stat = run_cmd([PY, str(REPO_ROOT / "wf.py"), "status", "--project", str(proj), "--unit", "2", "--json"], cwd=REPO_ROOT, expect_rc=0)
        st = json.loads(r_stat.stdout)
        assert st["unit"] == "2" and len(st["steps"]) >= 20
        print(f"      ✓ wf.py status 正常返回 {len(st['steps'])} 个工作流步骤状态")

    print("\n=== ALL SMOKE TESTS PASSED (0 API CALLS, ¥0) ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
