# -*- coding: utf-8 -*-
"""数字人视频课工作流 · 运行器（只用标准库，兼容 Python 3.6+）。

任何 Agent 或工作平台都通过它推进流程，规则写在代码里，不靠 Agent 自觉：
  - 花钱步骤不带 --go 只演练；带 --go 必须先有该步骤的确认记录（approve）。
  - 依赖步骤若是确认点，必须已被负责人确认；否则必须已有产物。
  - 先把一课完全定稿：第一个花钱的课时是“样板课”，它的 qa 未确认前，其他课时的花钱步骤一律拦下。

用法（--project 为课程项目根的绝对路径）：
  python wf.py list                                    列出全部步骤
  python wf.py show <步骤>                              查看步骤详情
  python wf.py init   --project P                      把脚本、模板、音效复制进项目（已存在的文件不覆盖）
  python wf.py status --project P --unit U [--json]    各步骤状态
  python wf.py check  <步骤> --project P [--unit U]     校验产物格式
  python wf.py approve <步骤> --project P --unit U --by 名字 [--note 说明] [--lang L]
  python wf.py run    <步骤> --project P --unit U [--lang L] [--go] [--json]
"""
import argparse
import datetime
import json
import os
import py_compile
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WF = json.load(open(os.path.join(HERE, "workflow.json"), encoding="utf-8"))
STEPS = dict((s["id"], s) for s in WF["steps"])
COPY_DIRS = ["tools", "animated", "subs", "templates", "prompts", "tests", os.path.join("assets", "sfx"),
             os.path.join("assets", "vendor"), os.path.join("assets", "fonts"), os.path.join("player", "i18n"),
             os.path.join("player", "src")]


def now():
    return datetime.datetime.now().isoformat(timespec="seconds")


def emit(args, event, **kw):
    """--json 时输出一行 JSON 事件（供工作平台读取）；否则输出中文提示。"""
    kw["event"] = event
    if getattr(args, "json", False):
        print(json.dumps(kw, ensure_ascii=False), flush=True)
    else:
        print(kw.get("msg") or json.dumps(kw, ensure_ascii=False), flush=True)


def fill(text, args):
    py = os.environ.get("COURSE_PY") or sys.executable
    return (text.replace("{project}", args.project or ".").replace("{unit}", str(getattr(args, "unit", "") or ""))
            .replace("{lang}", getattr(args, "lang", "") or "").replace("{py}", '"%s"' % py))


def wfdir(args, *parts):
    return os.path.join(args.project, ".wf", *parts)


def scope_unit(sid, unit):
    return "_course" if STEPS[sid].get("scope") == "course" else str(unit or "_course")


def approval_path(args, step, unit=None, lang=None):
    unit = scope_unit(step, args.unit if unit is None else unit)
    lang = getattr(args, "lang", None) if lang is None else lang
    name = step + ("." + lang if lang else "") + ".json"
    return wfdir(args, "approvals", unit, name)


def approved(args, step, unit=None, lang=None):
    return os.path.exists(approval_path(args, step, unit, lang))


def outputs_exist(args, step):
    outs = [o for o in step.get("outputs", []) if "（" not in o]
    if not outs:
        return None
    for o in outs:
        p = os.path.join(args.project, fill(o, args).rstrip("/"))
        if o.endswith("/"):
            if not (os.path.isdir(p) and os.listdir(p)):
                return False
        elif not os.path.exists(p):
            return False
    return True


def ran_ok(args, sid):
    log = wfdir(args, "runs.jsonl")
    if not os.path.exists(log):
        return False
    for line in open(log, encoding="utf-8"):
        r = json.loads(line)
        if r["step"] == sid and scope_unit(sid, r.get("unit")) == scope_unit(sid, args.unit) and r["rc"] == 0:
            return True
    return False


def state(args, sid):
    s = STEPS[sid]
    if s.get("checkpoint") and approved(args, sid):
        return "已确认"
    ok = outputs_exist(args, s)
    if ok or (ok is None and ran_ok(args, sid)):
        return "待确认" if s.get("checkpoint") else "已完成"
    if s["executor"] == "human" and not s.get("outputs"):
        return "待确认"
    return "未开始"


def unmet(args, sid):
    """返回未满足的依赖说明列表。"""
    bad = []
    for r in STEPS[sid].get("requires", []):
        st = state(args, r)
        need = "已确认" if STEPS[r].get("checkpoint") else "已完成"
        if st != need and st != "已确认":
            bad.append("%s（%s）当前「%s」，需要「%s」" % (r, STEPS[r]["name"], st, need))
    return bad


def pilot_block(args):
    """先把一课完全定稿：样板课 qa 未确认前，其他课时不许花钱。"""
    p = wfdir(args, "pilot_unit")
    if not os.path.exists(p):
        return None
    pilot = open(p, encoding="utf-8").read().strip()
    if pilot == str(args.unit) or approved(args, "qa", unit=pilot, lang=""):
        return None
    return "样板课 %s 的成片还没被负责人确认（qa），其他课时暂不能花钱。先把一课完全定稿。" % pilot


# ---------------- 命令 ----------------

def cmd_list(args):
    for s in WF["steps"]:
        flag = ("★花钱 " if s.get("paid") else "") + ("●确认点 " if s.get("checkpoint") else "")
        print("%-15s %s  %-6s %-6s %s%s" % (s["id"], s["stage"], s["executor"], s["runs_on"], flag, s["name"]))


def cmd_show(args):
    print(json.dumps(STEPS[args.step], ensure_ascii=False, indent=1))


def cmd_init(args):
    for d in COPY_DIRS:
        src, dst = os.path.join(HERE, d), os.path.join(args.project, d)
        for root, _, files in os.walk(src):
            if "__pycache__" in root:
                continue
            for f in files:
                a = os.path.join(root, f)
                b = os.path.join(dst, os.path.relpath(a, src))
                if os.path.exists(b):
                    print("跳过（已存在）：" + b)
                    continue
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.copy2(a, b)
    for d in ("data", "sources", "review", "shared", "units"):
        os.makedirs(os.path.join(args.project, d), exist_ok=True)
    for a, b in ((".env.example", ".env.example"), ("templates/brand.example.json", "data/brand.json"),
                 ("pytest.ini", "pytest.ini")):
        if not os.path.exists(os.path.join(args.project, b)):
            shutil.copy2(os.path.join(HERE, a), os.path.join(args.project, b))
    gi = os.path.join(args.project, ".gitignore")
    old = open(gi, encoding="utf-8").read() if os.path.exists(gi) else ""
    add = [x for x in (".env", ".env.local", ".wf/", "__pycache__/") if x not in old.split()]
    if add:
        with open(gi, "a", encoding="utf-8") as f:
            f.write(("\n" if old and not old.endswith("\n") else "") + "\n".join(add) + "\n")
    print("已初始化：" + os.path.abspath(args.project))
    print("下一步：把 .env.example 复制为 .env.local 填密钥，然后 python wf.py run env --project <项目根>")


def cmd_status(args):
    rows = []
    for s in WF["steps"]:
        rows.append({"step": s["id"], "stage": s["stage"], "name": s["name"], "state": state(args, s["id"]),
                     "paid": bool(s.get("paid")), "checkpoint": bool(s.get("checkpoint")),
                     "runs_on": s["runs_on"], "blocked_by": unmet(args, s["id"])})
    if args.json:
        print(json.dumps({"unit": args.unit, "steps": rows}, ensure_ascii=False))
        return
    for r in rows:
        tail = ("  ← 等待：" + "；".join(r["blocked_by"])) if r["blocked_by"] and r["state"] == "未开始" else ""
        print("%-15s %-4s %-5s %s%s" % (r["step"], r["stage"], r["state"], r["name"], tail))


def check_file(path):
    if path.endswith(".json"):
        json.load(open(path, encoding="utf-8"))
    elif path.endswith(".py"):
        py_compile.compile(path, doraise=True)


def cmd_check(args):
    s, errs = STEPS[args.step], []
    for o in s.get("outputs", []):
        if "（" in o or o.endswith("/"):
            continue
        p = os.path.join(args.project, fill(o, args))
        if not os.path.exists(p):
            errs.append("缺少产物：" + p)
            continue
        try:
            check_file(p)
        except Exception as e:  # noqa
            errs.append("格式错误：%s：%s" % (p, e))
            continue
        if p.endswith("outline.json"):
            d = json.load(open(p, encoding="utf-8"))
            for st in d.get("stages", []):
                for l in st.get("lessons", []):
                    if not l.get("basis"):
                        errs.append("第 %s 课缺少 basis（依据与来源）" % l.get("lesson"))
            if not d.get("stages"):
                errs.append("outline.json 没有 stages")
    if errs:
        print("\n".join(errs))
        sys.exit(1)
    print("通过：" + args.step)


def cmd_approve(args):
    p = approval_path(args, args.step)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    rec = {"step": args.step, "unit": args.unit, "lang": args.lang, "by": args.by, "note": args.note, "at": now()}
    json.dump(rec, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    emit(args, "approved", msg="已记录确认：%s（%s）by %s" % (args.step, STEPS[args.step]["name"], args.by), **rec)


def cmd_run(args):
    s = STEPS[args.step]
    if "command" not in s:
        emit(args, "manual", msg="该步骤没有自动命令，按说明执行：" + (s.get("guide") or s.get("prompt") or s["accept"]),
             step=s["id"])
        return
    go = bool(args.go and s.get("command_go"))
    bad = unmet(args, s["id"])
    if go:
        if not approved(args, s["id"]):
            bad.append("花钱步骤缺少确认记录：先演练（不带 --go）把估价给负责人看，再 python wf.py approve %s ..." % s["id"])
        pb = pilot_block(args)
        if pb:
            bad.append(pb)
    if bad and (go or not s.get("paid")):
        emit(args, "blocked", msg="已拦下：\n- " + "\n- ".join(bad), step=s["id"], reasons=bad)
        sys.exit(2)
    if go and not os.path.exists(wfdir(args, "pilot_unit")):
        os.makedirs(wfdir(args), exist_ok=True)
        open(wfdir(args, "pilot_unit"), "w", encoding="utf-8").write(str(args.unit))
    cmd = fill(s["command_go"] if go else s["command"], args)
    env = dict(os.environ, PYTHONIOENCODING="utf-8", COURSE_ROOT=args.project)
    for k, v in s.get("env", {}).items():
        if v == "":
            env.pop(k, None)
        else:
            env[k] = fill(v, args)
    emit(args, "start", msg="执行%s：%s" % ("（正式，会扣费）" if go else ("（演练）" if s.get("paid") else ""), cmd),
         step=s["id"], go=go, cmd=cmd, at=now())
    t0 = datetime.datetime.now()
    rc = subprocess.call(cmd, shell=True, cwd=args.project, env=env)
    rec = {"step": s["id"], "unit": args.unit, "lang": args.lang, "go": go, "rc": rc,
           "at": now(), "seconds": round((datetime.datetime.now() - t0).total_seconds(), 1)}
    os.makedirs(wfdir(args), exist_ok=True)
    with open(wfdir(args, "runs.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    emit(args, "done", msg="%s：%s，用时 %s 秒" % (s["name"], "成功" if rc == 0 else "失败（退出码 %d）" % rc, rec["seconds"]), **rec)
    sys.exit(rc)


def main():
    ap = argparse.ArgumentParser(description="数字人视频课工作流运行器")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("list")
    p = sub.add_parser("show"); p.add_argument("step", choices=sorted(STEPS))
    for name in ("init", "status", "check", "approve", "run"):
        p = sub.add_parser(name)
        if name in ("check", "approve", "run"):
            p.add_argument("step", choices=sorted(STEPS))
        p.add_argument("--project", required=True)
        p.add_argument("--unit", default="")
        p.add_argument("--lang", default="")
        p.add_argument("--json", action="store_true")
        if name == "approve":
            p.add_argument("--by", required=True)
            p.add_argument("--note", default="")
        if name == "run":
            p.add_argument("--go", action="store_true")
    args = ap.parse_args()
    if not args.cmd:
        ap.print_help()
        return
    if getattr(args, "project", None):
        args.project = os.path.abspath(args.project)
    {"list": cmd_list, "show": cmd_show, "init": cmd_init, "status": cmd_status,
     "check": cmd_check, "approve": cmd_approve, "run": cmd_run}[args.cmd](args)


if __name__ == "__main__":
    main()
