#!/usr/bin/env python3
"""Validate the T2 robot usage policy repository and its pull requests.

No third-party services are contacted.  The only non-stdlib dependency is
PyYAML (see requirements.txt).  The same script is used locally and by the
GitHub Actions workflow.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

try:
    import yaml
except ModuleNotFoundError:  # pragma: no cover - exercised only without deps
    print(
        "缺少依赖 PyYAML，请先运行：python3 -m pip install -r requirements.txt",
        file=sys.stderr,
    )
    raise SystemExit(2)

REPO_ROOT = Path(__file__).resolve().parent.parent

ALLOWED_ROLES = {"member", "maintainer"}
HANDLE_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
ROBOT_ID_RE = re.compile(r"^T2-[0-9]{3}$")
SERIAL_RE = re.compile(r"^[0-9]{8,32}$")
APP_ID_RE = re.compile(r"^[0-9]{8}-[a-z0-9]+(?:-[a-z0-9]+)*$")
DT_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?\+08:00$")
COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")
OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
REPO_NAME_RE = re.compile(r"^[A-Za-z0-9._-]{1,100}$")
LOCAL_TZ = dt.timezone(dt.timedelta(hours=8))

APP_REQUIRED = {
    "schema_version",
    "id",
    "status",
    "applicant",
    "robot",
    "starts_at",
    "ends_at",
    "location",
    "purpose",
    "supervisor",
    "firmware_version",
    "emergency_stop",
    "program",
    "safety_acknowledged",
}
APP_OPTIONAL = {"notes", "cancelled_at", "cancel_reason"}
PROGRAM_REQUIRED = {"repo", "branch", "commit"}
PROGRAM_OPTIONAL = {"version"}


class UniqueKeyLoader(yaml.SafeLoader):
    """A SafeLoader that refuses duplicate mapping keys."""


def _construct_mapping(loader: UniqueKeyLoader, node: yaml.MappingNode, deep: bool = False) -> Dict[Any, Any]:
    mapping: Dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in mapping
        except TypeError:
            raise yaml.constructor.ConstructorError(
                None, None, "mapping key is not hashable", key_node.start_mark
            )
        if duplicate:
            raise yaml.constructor.ConstructorError(
                None, None, "duplicate key %r" % (key,), key_node.start_mark
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping
)


def _is_text(value: Any, minimum: int = 1, maximum: int = 100000) -> bool:
    return isinstance(value, str) and minimum <= len(value.strip()) <= maximum


def parse_yaml_text(text: str, label: str, errors: List[str]) -> Any:
    try:
        return yaml.load(text, Loader=UniqueKeyLoader)
    except yaml.YAMLError as exc:
        message = " ".join(str(exc).split())
        errors.append("%s: YAML 解析失败：%s" % (label, message[:500]))
        return None


def _parse_cn_datetime(value: Any) -> Tuple[Optional[dt.datetime], Optional[str]]:
    """Parse the repository's required ISO 8601 +08:00 timestamp."""
    if not isinstance(value, str) or not DT_RE.fullmatch(value):
        return None, "必须形如 2026-12-24T14:00:00+08:00（ISO 8601，固定 +08:00 时区）"
    try:
        parsed = dt.datetime.fromisoformat(value)
    except ValueError:
        return None, "不是有效的日期时间（请检查日期是否存在）"
    if parsed.tzinfo is None or parsed.utcoffset() != dt.timedelta(hours=8):
        return None, "必须带 +08:00 时区"
    return parsed, None


class Registry:
    def __init__(self, people: Dict[str, Dict[str, Any]], robots: Dict[str, Dict[str, Any]]):
        self.people = people
        self.robots = robots

    def person(self, handle: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(handle, str):
            return None
        return self.people.get(handle.lower())

    def has_role(self, handle: Any, role: str) -> bool:
        person = self.person(handle)
        return bool(person and role in person["roles"])


def _parse_people(
    data: Any, allow_legacy_supervisor_role: bool = False
) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    errors: List[str] = []
    out: Dict[str, Dict[str, Any]] = {}
    label = "governance/people.yml"
    if not isinstance(data, dict):
        return out, ["%s: 顶层必须是映射" % label]
    for key in data:
        if not isinstance(key, str):
            errors.append("%s: 顶层键必须是字符串" % label)
    unknown = set(k for k in data if isinstance(k, str)) - {"schema_version", "people"}
    if unknown:
        errors.append("%s: 不认识的顶层字段：%s" % (label, ", ".join(sorted(unknown))))
    if type(data.get("schema_version")) is not int or data.get("schema_version") != 1:
        errors.append("%s: schema_version 必须为整数 1" % label)
    people = data.get("people")
    if not isinstance(people, list) or not people:
        errors.append("%s: people 必须是非空列表" % label)
        return out, errors
    for index, entry in enumerate(people):
        item = "%s people[%d]" % (label, index)
        if not isinstance(entry, dict):
            errors.append("%s: 必须是映射" % item)
            continue
        extra = set(str(k) for k in entry) - {"github", "name", "roles"}
        if extra:
            errors.append("%s: 不认识的字段：%s" % (item, ", ".join(sorted(extra))))
        github = entry.get("github")
        name = entry.get("name")
        roles = entry.get("roles")
        if not isinstance(github, str) or not HANDLE_RE.fullmatch(github):
            errors.append("%s: github 必须是有效的 GitHub 用户名" % item)
            continue
        if not _is_text(name, 1, 80):
            errors.append("%s: name 必须是 1–80 个字符的非空字符串" % item)
        if not isinstance(roles, list) or not roles:
            errors.append("%s: roles 必须是非空列表" % item)
            canonical_roles = set()
        else:
            role_strings = [r for r in roles if isinstance(r, str)]
            if len(role_strings) != len(roles):
                errors.append("%s: roles 只能包含字符串" % item)
            # v1.0 of people.yml had a separate "supervisor" role. It is no
            # longer part of the model, but an existing main branch must stay
            # readable while a migration PR is being validated against it.
            accepted_roles = set(ALLOWED_ROLES)
            if allow_legacy_supervisor_role:
                accepted_roles.add("supervisor")
            bad_roles = sorted(set(role_strings) - accepted_roles)
            if bad_roles:
                errors.append("%s: 不认识的 role：%s" % (item, ", ".join(bad_roles)))
            canonical_roles = set(role_strings) & ALLOWED_ROLES
        folded = github.lower()
        if folded in out:
            errors.append("%s: GitHub 用户名重复（不区分大小写）：%s" % (item, github))
            continue
        out[folded] = {"github": github, "name": name, "roles": canonical_roles}
    if out:
        if not any("maintainer" in p["roles"] for p in out.values()):
            errors.append("%s: 至少需要一名 maintainer（管理员）" % label)
        if not any("member" in p["roles"] for p in out.values()):
            errors.append("%s: 至少需要一名 member（团队成员）" % label)
    return out, errors


def _parse_robots(data: Any) -> Tuple[Dict[str, Dict[str, Any]], List[str]]:
    errors: List[str] = []
    out: Dict[str, Dict[str, Any]] = {}
    label = "governance/robots.yml"
    if not isinstance(data, dict):
        return out, ["%s: 顶层必须是映射" % label]
    unknown = set(k for k in data if isinstance(k, str)) - {"schema_version", "robots"}
    if unknown:
        errors.append("%s: 不认识的顶层字段：%s" % (label, ", ".join(sorted(unknown))))
    if type(data.get("schema_version")) is not int or data.get("schema_version") != 1:
        errors.append("%s: schema_version 必须为整数 1" % label)
    robots = data.get("robots")
    if not isinstance(robots, list) or not robots:
        errors.append("%s: robots 必须是非空列表" % label)
        return out, errors
    serials: Dict[str, str] = {}
    for index, entry in enumerate(robots):
        item = "%s robots[%d]" % (label, index)
        if not isinstance(entry, dict):
            errors.append("%s: 必须是映射" % item)
            continue
        extra = set(str(k) for k in entry) - {"id", "model", "serial"}
        if extra:
            errors.append("%s: 不认识的字段：%s" % (item, ", ".join(sorted(extra))))
        robot_id = entry.get("id")
        model = entry.get("model")
        serial = entry.get("serial")
        if not isinstance(robot_id, str) or not ROBOT_ID_RE.fullmatch(robot_id):
            errors.append("%s: id 必须形如 T2-228" % item)
            continue
        if not _is_text(model, 1, 80):
            errors.append("%s: model 必须是非空字符串" % item)
        if not isinstance(serial, str) or not SERIAL_RE.fullmatch(serial):
            errors.append("%s: serial 必须是加引号的数字字符串（不要丢失前导零）" % item)
        if robot_id in out:
            errors.append("%s: 机器人编号重复：%s" % (item, robot_id))
            continue
        if isinstance(serial, str) and serial in serials:
            errors.append(
                "%s: 序列号 %s 与 %s 重复" % (item, serial, serials[serial])
            )
        if isinstance(serial, str):
            serials[serial] = robot_id
        out[robot_id] = {"id": robot_id, "model": model, "serial": serial}
    return out, errors


def build_registry(
    people_text: str,
    robots_text: str,
    *,
    allow_legacy_supervisor_role: bool = False,
) -> Tuple[Registry, List[str]]:
    errors: List[str] = []
    people_data = parse_yaml_text(people_text, "governance/people.yml", errors)
    robots_data = parse_yaml_text(robots_text, "governance/robots.yml", errors)
    people, people_errors = (
        _parse_people(people_data, allow_legacy_supervisor_role)
        if people_data is not None
        else ({}, [])
    )
    robots, robot_errors = _parse_robots(robots_data) if robots_data is not None else ({}, [])
    errors.extend(people_errors)
    errors.extend(robot_errors)
    return Registry(people, robots), errors


def _valid_branch_name(value: Any) -> Optional[str]:
    if not isinstance(value, str) or not value or len(value) > 200:
        return "必须是非空的字符串，且不超过 200 个字符"
    if value.strip() != value:
        return "首尾不能有空白"
    if any(ch.isspace() or ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return "不能包含空白或控制字符"
    if value.startswith(("/", ".", "-")) or value.endswith(("/", ".", ".lock")):
        return "不能以 /、.、- 开头，也不能以 /、.、.lock 结尾"
    if ".." in value or "//" in value or "@{" in value:
        return "不能包含 ..、// 或 @{"
    if any(ch in value for ch in "~^:?*[\\"):
        return "包含 Git 不允许的字符（~ ^ : ? * [ \\）"
    return None


def _validate_repo_url(value: Any) -> Optional[str]:
    if not isinstance(value, str) or not value or len(value) > 300:
        return "必须是 https://github.com/<owner>/<repo> 形式的字符串"
    try:
        parsed = urlparse(value)
    except ValueError:
        return "不是合法 URL"
    if parsed.scheme != "https" or (parsed.hostname or "").lower() != "github.com":
        return "必须使用 https://github.com/<owner>/<repo>"
    if parsed.username is not None or parsed.password is not None:
        return "不得包含用户名或 token"
    try:
        port = parsed.port
    except ValueError:
        port = -1
    if port not in (None, 443):
        return "不能包含自定义端口"
    if parsed.query or parsed.fragment:
        return "不能包含查询参数或片段（不要放 token）"
    path = parsed.path
    if path.startswith("/"):
        path = path[1:]
    if path.endswith("/"):
        path = path[:-1]
    parts = path.split("/")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        return "必须形如 https://github.com/<owner>/<repo>"
    owner, repo = parts
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not OWNER_RE.fullmatch(owner) or not REPO_NAME_RE.fullmatch(repo) or repo in (".", ".."):
        return "owner 或 repo 名称无效"
    return None


def validate_application_doc(doc: Any, rel_path: str, registry: Registry) -> List[str]:
    errors: List[str] = []

    def err(message: str) -> None:
        errors.append("%s: %s" % (rel_path, message))

    if not isinstance(doc, dict):
        return ["%s: 顶层必须是映射（YAML object）" % rel_path]

    non_string_keys = [k for k in doc.keys() if not isinstance(k, str)]
    if non_string_keys:
        err("顶层键必须是字符串")
        return errors
    missing = sorted(APP_REQUIRED - set(doc.keys()))
    if missing:
        err("缺少必填字段：%s" % ", ".join(missing))
    extra = sorted(set(doc.keys()) - APP_REQUIRED - APP_OPTIONAL)
    if extra:
        err("不认识的字段：%s" % ", ".join(extra))

    if "schema_version" in doc and (type(doc.get("schema_version")) is not int or doc.get("schema_version") != 1):
        err("schema_version 必须为整数 1")

    app_id = doc.get("id")
    id_ok = False
    if "id" in doc:
        if not isinstance(app_id, str) or len(app_id) > 80 or not APP_ID_RE.fullmatch(app_id):
            err("id 必须形如 20261224-kick-v5c（YYYYMMDD-小写字母数字短标题，总长不超过 80）")
        else:
            try:
                dt.datetime.strptime(app_id[:8], "%Y%m%d")
                id_ok = True
            except ValueError:
                err("id 的前 8 位不是有效日期")

    start_dt: Optional[dt.datetime] = None
    end_dt: Optional[dt.datetime] = None
    for field in ("starts_at", "ends_at"):
        if field not in doc:
            continue
        parsed, problem = _parse_cn_datetime(doc.get(field))
        if problem:
            err("%s %s" % (field, problem))
        elif field == "starts_at":
            start_dt = parsed
        else:
            end_dt = parsed
    if start_dt is not None and end_dt is not None and start_dt >= end_dt:
        err("starts_at 必须早于 ends_at")

    if id_ok and start_dt is not None:
        if app_id[:8] != start_dt.strftime("%Y%m%d"):
            err("id 的日期部分必须等于 starts_at 在 +08:00 的日期（%s）" % start_dt.strftime("%Y%m%d"))
        expected = PurePosixPath(
            "applications",
            start_dt.strftime("%Y"),
            start_dt.strftime("%m"),
            app_id + ".yml",
        )
        if PurePosixPath(rel_path) != expected:
            err("文件路径必须是 %s" % expected.as_posix())

    status = doc.get("status")
    if "status" in doc and status not in ("active", "cancelled"):
        err("status 只能是 active 或 cancelled")

    if status == "cancelled":
        if "cancelled_at" not in doc:
            err("status 为 cancelled 时必须填写 cancelled_at")
        else:
            _, problem = _parse_cn_datetime(doc.get("cancelled_at"))
            if problem:
                err("cancelled_at " + problem)
        if "cancel_reason" not in doc:
            err("status 为 cancelled 时必须填写 cancel_reason")
        elif not _is_text(doc.get("cancel_reason"), 1, 500):
            err("cancel_reason 必须是 1–500 个字符的非空字符串")
    elif status == "active":
        for field in ("cancelled_at", "cancel_reason"):
            if field in doc:
                err("%s 只能在 status 为 cancelled 时填写" % field)

    for field, minimum, maximum in (
        ("location", 1, 200),
        ("purpose", 5, 4000),
        ("firmware_version", 1, 64),
        ("emergency_stop", 1, 1000),
    ):
        if field in doc and not _is_text(doc.get(field), minimum, maximum):
            err("%s 必须是长度 %d–%d 的非空字符串" % (field, minimum, maximum))

    if "notes" in doc and not _is_text(doc.get("notes"), 1, 2000):
        err("notes 必须是 1–2000 个字符的非空字符串")

    if doc.get("safety_acknowledged") is not True:
        err("safety_acknowledged 必须为布尔值 true")

    applicant = doc.get("applicant")
    if "applicant" in doc:
        if not isinstance(applicant, str) or not HANDLE_RE.fullmatch(applicant):
            err("applicant 必须是有效的 GitHub 用户名")
        else:
            person = registry.person(applicant)
            if person is None:
                err("申请人 %s 不在 governance/people.yml 中" % applicant)
            elif "member" not in person["roles"]:
                err("申请人 %s 没有 member 角色，不能提交申请" % applicant)

    supervisor = doc.get("supervisor")
    if "supervisor" in doc:
        if not isinstance(supervisor, str) or not HANDLE_RE.fullmatch(supervisor):
            err("supervisor 必须是有效的 GitHub 用户名")
        elif isinstance(applicant, str) and applicant.lower() != supervisor.lower():
            err("supervisor 必须等于 applicant：申请人本人就是本次使用的现场监督人")

    if "robot" in doc:
        robot = doc.get("robot")
        if not isinstance(robot, str) or robot not in registry.robots:
            err("robot %r 不在 governance/robots.yml 的登记表中" % (robot,))

    if "program" in doc:
        program = doc.get("program")
        if not isinstance(program, dict):
            err("program 必须是包含 repo、branch、commit 的映射")
        else:
            p_missing = sorted(PROGRAM_REQUIRED - set(program.keys()))
            if p_missing:
                err("program 缺少必填字段：%s" % ", ".join(p_missing))
            p_extra = sorted(set(program.keys()) - PROGRAM_REQUIRED - PROGRAM_OPTIONAL)
            if p_extra:
                err("program 有不认识的字段：%s" % ", ".join(str(x) for x in p_extra))

            if "repo" in program:
                problem = _validate_repo_url(program.get("repo"))
                if problem:
                    err("program.repo " + problem)
            if "branch" in program:
                problem = _valid_branch_name(program.get("branch"))
                if problem:
                    err("program.branch " + problem)
            if "commit" in program:
                commit = program.get("commit")
                if not isinstance(commit, str) or not COMMIT_RE.fullmatch(commit):
                    err("program.commit 必须是完整 40 位小写十六进制 commit SHA")
            if "version" in program:
                version = program.get("version")
                if not _is_text(version, 1, 64) or "\n" in version or "\r" in version:
                    err("program.version 必须是 1–64 个字符的单行非空字符串（可选）")

    return errors


def validate_repository(root: Path) -> List[str]:
    """Validate registries and every application in the working tree."""
    root = Path(root)
    errors: List[str] = []

    def read_text(rel_path: str) -> Optional[str]:
        try:
            return (root / rel_path).read_text(encoding="utf-8")
        except OSError as exc:
            errors.append("%s: 无法读取：%s" % (rel_path, exc))
            return None

    people_text = read_text("governance/people.yml")
    robots_text = read_text("governance/robots.yml")
    if people_text is None or robots_text is None:
        return errors
    registry, registry_errors = build_registry(people_text, robots_text)
    errors.extend(registry_errors)

    apps_dir = root / "applications"
    loaded: List[Tuple[str, Dict[str, Any]]] = []
    if not apps_dir.is_dir():
        errors.append("applications/: 缺少目录")
    else:
        for path in sorted(apps_dir.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(root).as_posix()
            if path.name == "README.md":
                continue
            if path.name.startswith("."):
                continue
            if path.suffix == ".yaml":
                errors.append("%s: 申请文件必须使用 .yml 后缀" % rel)
                continue
            if path.suffix != ".yml":
                errors.append("%s: applications/ 下只能放申请 YAML 文件" % rel)
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except OSError as exc:
                errors.append("%s: 无法读取：%s" % (rel, exc))
                continue
            doc = parse_yaml_text(text, rel, errors)
            if doc is None:
                continue
            errors.extend(validate_application_doc(doc, rel, registry))
            if isinstance(doc, dict):
                loaded.append((rel, doc))

    intervals_by_robot: Dict[str, List[Tuple[dt.datetime, dt.datetime, str, str]]] = {}
    for rel, doc in loaded:
        if doc.get("status") != "active":
            continue
        robot = doc.get("robot")
        if not isinstance(robot, str):
            continue
        start_dt, _ = _parse_cn_datetime(doc.get("starts_at"))
        end_dt, _ = _parse_cn_datetime(doc.get("ends_at"))
        if start_dt is None or end_dt is None or start_dt >= end_dt:
            continue
        app_id = doc.get("id") if isinstance(doc.get("id"), str) else rel
        intervals_by_robot.setdefault(robot, []).append((start_dt, end_dt, app_id, rel))

    for robot in sorted(intervals_by_robot):
        intervals = sorted(intervals_by_robot[robot], key=lambda item: (item[0], item[1]))
        for i in range(len(intervals)):
            for j in range(i + 1, len(intervals)):
                a_start, a_end, a_id, _ = intervals[i]
                b_start, b_end, b_id, _ = intervals[j]
                if a_start < b_end and b_start < a_end:
                    errors.append(
                        "时间冲突：申请 %s 与 %s 在 %s 上的使用时段重叠；"
                        "同一机器人同一时间只能有一条 active 申请（未合并的 PR 不占时段，先合并的先生效）"
                        % (a_id, b_id, robot)
                    )

    return _dedupe(errors)


class GitError(RuntimeError):
    pass


def _git(root: Path, args: List[str], check: bool = True) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["git", "-C", str(root)] + args,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and result.returncode != 0:
        raise GitError(result.stderr.strip() or result.stdout.strip() or "git command failed")
    return result


def _git_show(root: Path, commit: str, path: str) -> Optional[str]:
    result = _git(root, ["show", "%s:%s" % (commit, path)], check=False)
    if result.returncode != 0:
        return None
    return result.stdout


def _parse_pr_time(value: str) -> dt.datetime:
    value = value.strip()
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    parsed = dt.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt.timezone.utc)
    return parsed.astimezone(dt.timezone.utc)


def validate_pull_request(
    root: Path,
    *,
    author: str,
    head_ref: str,
    base_sha: str,
    pr_created_at: Optional[str] = None,
    now: Optional[dt.datetime] = None,
) -> List[str]:
    """PR-specific checks on top of validate_repository().

    The workflow checks out the pull-request merge commit, so the working tree
    already contains the latest base branch.  Authorisation decisions use the
    base commit's people registry, not a possibly modified PR copy.
    """
    root = Path(root)
    errors: List[str] = []
    author = (author or "").strip()
    head_ref = (head_ref or "").strip()
    base_sha = (base_sha or "").strip()
    if not author or not head_ref or not base_sha:
        return ["PR 校验缺少必要信息（PR_AUTHOR / PR_HEAD_REF / BASE_SHA）。"]

    try:
        _git(root, ["cat-file", "-e", "%s^{commit}" % base_sha])
    except GitError:
        return ["找不到 base commit %s；请确认 checkout 使用 fetch-depth: 0。" % base_sha[:12]]

    try:
        merge_base = _git(root, ["merge-base", base_sha, "HEAD"]).stdout.strip()
        diff_output = _git(
            root, ["diff", "--name-status", "--no-renames", merge_base, "HEAD"]
        ).stdout
    except GitError as exc:
        return ["无法比较 PR 与 base：%s" % exc]

    changed: List[Tuple[str, str]] = []
    for line in diff_output.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        changed.append((parts[0][0], parts[-1]))

    people_text = _git_show(root, base_sha, "governance/people.yml")
    robots_text = _git_show(root, base_sha, "governance/robots.yml")
    if people_text is None or robots_text is None:
        return errors + ["base 中缺少 governance/people.yml 或 governance/robots.yml。"]
    # The base branch can still have the v1.0 registry shape while a PR is
    # migrating it to v1.1. Only the PR head is validated with the current
    # strict role list.
    base_registry, base_errors = build_registry(
        people_text, robots_text, allow_legacy_supervisor_role=True
    )
    errors.extend(base_errors)

    is_maintainer = base_registry.has_role(author, "maintainer")
    is_member = base_registry.has_role(author, "member")

    app_changes = [
        (status, path)
        for status, path in changed
        if path.startswith("applications/") and path.endswith(".yml")
    ]

    if not app_changes:
        if not is_maintainer:
            errors.append(
                "PR 作者 @%s 不是 main 上的 maintainer；普通成员只能通过 PR 新增/修改一条申请文件，"
                "不能修改规范、名单、脚本等维护性内容。" % author
            )
        errors.extend(validate_repository(root))
        return _dedupe(errors)

    if len(app_changes) != 1:
        errors.append("一个 PR 只能新增或修改一条申请（只能有一个 applications/**/*.yml 文件变更）。")
        errors.extend(validate_repository(root))
        return _dedupe(errors)

    status_char, app_path = app_changes[0]

    if not is_maintainer:
        other = [path for _, path in changed if path != app_path]
        if other:
            errors.append(
                "普通成员的申请 PR 只能修改对应的申请文件，不能包含其他文件变更：%s"
                % ", ".join(other[:5])
            )

    if status_char == "D":
        errors.append("不能删除申请文件；取消申请请修改该文件并设置 status: cancelled。")
    elif status_char not in ("A", "M"):
        errors.append("不支持的申请文件变更类型：%s（只允许新增或修改）" % status_char)

    head_doc: Any = None
    try:
        new_text = (root / app_path).read_text(encoding="utf-8")
        head_doc = parse_yaml_text(new_text, app_path, errors)
    except OSError as exc:
        errors.append("%s: 无法读取 PR 中的申请文件：%s" % (app_path, exc))

    old_doc: Any = None
    if status_char == "M":
        old_text = _git_show(root, base_sha, app_path)
        if old_text is None:
            errors.append("%s: 在 base 中找不到这个已有申请文件（不允许改路径或重命名申请）。" % app_path)
        else:
            old_doc = parse_yaml_text(old_text, app_path + " (base)", errors)

    if not isinstance(head_doc, dict):
        errors.extend(validate_repository(root))
        return _dedupe(errors)

    applicant = head_doc.get("applicant")
    if status_char == "A":
        if not is_member:
            errors.append("PR 作者 @%s 在 main 的 governance/people.yml 中没有 member 角色，不能提交申请。" % author)
        if isinstance(applicant, str) and applicant.lower() != author.lower():
            errors.append("applicant 必须等于 PR 作者 @%s（当前填写的是 %s）。" % (author, applicant))
    elif status_char == "M":
        if isinstance(old_doc, dict):
            old_applicant = old_doc.get("applicant")
            if not isinstance(old_applicant, str) or not isinstance(applicant, str) or old_applicant.lower() != applicant.lower():
                errors.append("修改已有申请时不能更改 applicant。")
            is_owner = isinstance(old_applicant, str) and old_applicant.lower() == author.lower()
            if not is_owner and not is_maintainer:
                errors.append(
                    "只有原申请人本人 @%s 或管理员可以修改已合并的申请；@%s 当前无权修改。"
                    % (old_applicant if isinstance(old_applicant, str) else "?", author)
                )
            if old_doc.get("status") == "cancelled" and head_doc.get("status") == "active":
                errors.append("已取消（cancelled）的申请不能重新激活；请新建一条申请。")

    app_id = head_doc.get("id")
    if isinstance(app_id, str) and app_id:
        expected_branch = "apply/%s/%s" % (author, app_id)
        if head_ref.lower() != expected_branch.lower():
            errors.append("分支名必须是 %s（当前是 %s）。" % (expected_branch, head_ref))

    if head_doc.get("status") == "active":
        start_dt, _ = _parse_cn_datetime(head_doc.get("starts_at"))
        if start_dt is not None:
            current = now or dt.datetime.now(dt.timezone.utc)
            if current.tzinfo is None:
                current = current.replace(tzinfo=dt.timezone.utc)
            if start_dt <= current.astimezone(dt.timezone.utc):
                errors.append("starts_at 必须晚于当前时间；已开始或已过期的时间窗不能提交为 active。")
            if pr_created_at:
                try:
                    created = _parse_pr_time(pr_created_at)
                except ValueError:
                    errors.append("无法解析 PR 创建时间：%r" % pr_created_at)
                else:
                    if start_dt - created < dt.timedelta(hours=24):
                        errors.append(
                            "starts_at 必须比 PR 创建时间至少晚 24 小时（当前提前量不足；请先改约时间）。"
                        )

    errors.extend(validate_repository(root))
    return _dedupe(errors)


def _dedupe(errors: List[str]) -> List[str]:
    seen = set()
    result = []
    for error in errors:
        if error not in seen:
            seen.add(error)
            result.append(error)
    return result


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Validate T2 robot usage repository")
    parser.add_argument("--root", default=str(REPO_ROOT), help="repository root")
    parser.add_argument(
        "--pr",
        action="store_true",
        help="also run pull-request checks using PR_AUTHOR, PR_HEAD_REF, BASE_SHA and optional PR_CREATED_AT",
    )
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()

    errors = validate_repository(root)
    if args.pr:
        errors.extend(
            validate_pull_request(
                root,
                author=os.environ.get("PR_AUTHOR", ""),
                head_ref=os.environ.get("PR_HEAD_REF", ""),
                base_sha=os.environ.get("BASE_SHA", ""),
                pr_created_at=os.environ.get("PR_CREATED_AT") or None,
            )
        )

    errors = _dedupe(errors)
    if errors:
        print("校验失败（validate failed）：", file=sys.stderr)
        for error in errors:
            print("- %s" % error, file=sys.stderr)
        return 1

    print("OK: T2 robot usage validation passed.")
    if args.pr:
        print("提示：CI 通过只表示自动校验通过；仍需要实验室负责人（maintainer / code owner）批准并合并后才生效。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
