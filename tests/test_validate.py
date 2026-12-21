"""Self-tests for scripts/validate.py (run with python3 -m unittest discover -s tests -v)."""
from __future__ import annotations

import copy
import datetime as dt
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import validate as v  # noqa: E402

PEOPLE_YML = """schema_version: 1
people:
  - github: alice
    name: Alice
    roles: [member]
  - github: bob
    name: Bob
    roles: [member, maintainer]
  - github: carol
    name: Carol
    roles: [member]
  - github: dave
    name: Dave
    roles: [member]
  - github: erin
    name: Erin
    roles: [member]
"""

ROBOTS_YML = """schema_version: 1
robots:
  - id: T2-228
    model: Booster T2
    serial: "02022026080058"
  - id: T2-231
    model: Booster T2
    serial: "02022026080061"
  - id: T2-235
    model: Booster T2
    serial: "02022026080065"
"""

APP_PATH = "applications/2027/01/20270115-kick-test.yml"
CREATED_AT = "2027-01-13T00:00:00Z"
NOW = dt.datetime(2027, 1, 13, 1, 0, tzinfo=dt.timezone.utc)


def make_app(**overrides):
    doc = {
        "schema_version": 1,
        "id": "20270115-kick-test",
        "status": "active",
        "applicant": "alice",
        "robot": "T2-228",
        "starts_at": "2027-01-15T14:00:00+08:00",
        "ends_at": "2027-01-15T17:00:00+08:00",
        "location": "实验室足球测试区",
        "purpose": "验证踢球动作在实机上的稳定性，按现场手册分级测试。",
        "supervisor": "alice",
        "firmware_version": "1.7.3.6",
        "emergency_stop": "申请人保管遥控器，异常时立即急停并切阻尼。",
        "program": {
            "repo": "https://github.com/example/t2-test",
            "branch": "main",
            "commit": "a" * 40,
            "version": "v1.0",
        },
        "safety_acknowledged": True,
    }
    doc.update(overrides)
    return doc


def dump(doc):
    return yaml.safe_dump(doc, allow_unicode=True, sort_keys=False)


class ApplicationDocumentTests(unittest.TestCase):
    def setUp(self):
        self.registry, errors = v.build_registry(PEOPLE_YML, ROBOTS_YML)
        self.assertEqual(errors, [])
        self.doc = make_app()

    def check(self, doc=None, path=APP_PATH):
        return v.validate_application_doc(self.doc if doc is None else doc, path, self.registry)

    def assertHasError(self, errors, needle):
        self.assertTrue(
            any(needle in error for error in errors),
            "expected %r in %r" % (needle, errors),
        )

    def test_valid_application(self):
        self.assertEqual(self.check(), [])

    def test_optional_fields(self):
        doc = make_app()
        del doc["program"]["version"]
        doc["notes"] = "可选备注"
        self.assertEqual(self.check(doc), [])

    def test_missing_required_field(self):
        doc = make_app()
        del doc["supervisor"]
        self.assertHasError(self.check(doc), "supervisor")

    def test_unknown_field_rejected(self):
        doc = make_app(extra="nope")
        self.assertHasError(self.check(doc), "不认识的字段")

    def test_safety_ack_must_be_true(self):
        self.assertHasError(self.check(make_app(safety_acknowledged=False)), "safety_acknowledged")

    def test_supervisor_must_equal_applicant(self):
        self.assertHasError(self.check(make_app(supervisor="bob")), "supervisor 必须等于 applicant")

    def test_supervisor_must_be_valid_handle(self):
        self.assertHasError(self.check(make_app(supervisor="not a handle")), "supervisor 必须是有效的 GitHub 用户名")

    def test_applicant_needs_member_role(self):
        registry, errors = v.build_registry(
            PEOPLE_YML + "  - github: outsider\n    name: Outsider\n    roles: [maintainer]\n",
            ROBOTS_YML,
        )
        self.assertEqual(errors, [])
        doc = make_app(applicant="outsider", supervisor="outsider")
        errors = v.validate_application_doc(doc, APP_PATH, registry)
        self.assertHasError(errors, "没有 member 角色")

    def test_unknown_robot(self):
        self.assertHasError(self.check(make_app(robot="T2-999")), "不在 governance/robots.yml")

    def test_bad_commit_formats(self):
        for bad in ("abc123", "A" * 40, "g" * 40, "a" * 39, "a" * 41, 123):
            with self.subTest(bad=bad):
                doc = make_app()
                doc["program"]["commit"] = bad
                self.assertHasError(self.check(doc), "program.commit")

    def test_bad_repo_urls(self):
        bad_urls = [
            "http://github.com/example/t2-test",
            "https://gitlab.com/example/t2-test",
            "https://github.com/example",
            "https://github.com/example/t2-test?token=secret",
            "https://user:token@github.com/example/t2-test",
            "https://github.com/example/t2-test/tree/main",
            "not-a-url",
        ]
        for bad in bad_urls:
            with self.subTest(bad=bad):
                doc = make_app()
                doc["program"]["repo"] = bad
                self.assertHasError(self.check(doc), "program.repo")

    def test_repo_url_accepts_dot_git_and_trailing_slash(self):
        for good in (
            "https://github.com/example/t2-test.git",
            "https://github.com/example/t2-test/",
        ):
            with self.subTest(good=good):
                doc = make_app()
                doc["program"]["repo"] = good
                self.assertEqual(self.check(doc), [])

    def test_bad_branch(self):
        for bad in ("", "has space", "..", "a..b", "bad~name", "/leading", "-leading"):
            with self.subTest(bad=bad):
                doc = make_app()
                doc["program"]["branch"] = bad
                self.assertHasError(self.check(doc), "program.branch")

    def test_time_requires_plus_08(self):
        for bad in (
            "2027-01-15T14:00:00",
            "2027-01-15T14:00:00Z",
            "2027-01-15T14:00:00+00:00",
            "2027-02-30T14:00:00+08:00",
            "2027-01-15 14:00:00+08:00",
        ):
            with self.subTest(bad=bad):
                self.assertHasError(self.check(make_app(starts_at=bad)), "starts_at")

    def test_end_must_be_after_start(self):
        doc = make_app(ends_at="2027-01-15T14:00:00+08:00")
        self.assertHasError(self.check(doc), "starts_at 必须早于 ends_at")

    def test_purpose_minimum_length(self):
        self.assertHasError(self.check(make_app(purpose="测试一下")), "purpose")

    def test_id_date_and_path_must_match(self):
        self.assertHasError(self.check(path="applications/2027/02/20270115-kick-test.yml"), "文件路径必须是")
        doc = make_app(id="20270116-kick-test")
        errors = self.check(doc)
        self.assertHasError(errors, "id 的日期部分必须等于")
        self.assertHasError(errors, "文件路径必须是")

    def test_invalid_id_format(self):
        for bad in ("20270115-Kick", "20270115-kick_test", "20270115", "kick-test"):
            with self.subTest(bad=bad):
                self.assertHasError(self.check(make_app(id=bad)), "id 必须形如")

    def test_cancelled_requires_fields(self):
        doc = make_app(status="cancelled")
        errors = self.check(doc)
        self.assertHasError(errors, "cancelled_at")
        self.assertHasError(errors, "cancel_reason")

    def test_cancelled_valid(self):
        doc = make_app(
            status="cancelled",
            cancelled_at="2027-01-14T10:00:00+08:00",
            cancel_reason="计划变更",
        )
        self.assertEqual(self.check(doc), [])

    def test_active_cannot_have_cancel_fields(self):
        doc = make_app(cancelled_at="2027-01-14T10:00:00+08:00")
        self.assertHasError(self.check(doc), "只能在 status 为 cancelled 时填写")

    def test_duplicate_yaml_keys_rejected(self):
        errors = []
        parsed = v.parse_yaml_text("schema_version: 1\nschema_version: 1\n", "x.yml", errors)
        self.assertIsNone(parsed)
        self.assertHasError(errors, "YAML 解析失败")

    def test_duplicate_registry_handles_rejected(self):
        registry, errors = v.build_registry(
            PEOPLE_YML
            + "  - github: Alice\n    name: Duplicate\n    roles: [member]\n",
            ROBOTS_YML,
        )
        self.assertTrue(any("重复" in e for e in errors), errors)

    def test_legacy_supervisor_role_only_accepted_for_pr_base(self):
        legacy_people = PEOPLE_YML.replace(
            "roles: [member, maintainer]", "roles: [member, supervisor, maintainer]", 1
        )
        _, strict_errors = v.build_registry(legacy_people, ROBOTS_YML)
        self.assertTrue(any("supervisor" in e for e in strict_errors), strict_errors)
        _, migration_errors = v.build_registry(
            legacy_people, ROBOTS_YML, allow_legacy_supervisor_role=True
        )
        self.assertEqual(migration_errors, [])


class RepositoryValidationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "governance").mkdir()
        (self.root / "governance" / "people.yml").write_text(PEOPLE_YML, encoding="utf-8")
        (self.root / "governance" / "robots.yml").write_text(ROBOTS_YML, encoding="utf-8")
        (self.root / "applications").mkdir()

    def write_app(self, doc, rel=None):
        rel = rel or ("applications/%s/%s/%s.yml" % (
            doc["starts_at"][0:4], doc["starts_at"][5:7], doc["id"]
        ))
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(dump(doc), encoding="utf-8")

    def test_empty_application_list_is_valid(self):
        self.assertEqual(v.validate_repository(self.root), [])

    def test_overlap_same_robot_rejected(self):
        self.write_app(make_app())
        self.write_app(make_app(
            id="20270115-kick-test-b",
            starts_at="2027-01-15T16:30:00+08:00",
            ends_at="2027-01-15T19:00:00+08:00",
        ))
        errors = v.validate_repository(self.root)
        self.assertTrue(any("时间冲突" in e and "T2-228" in e for e in errors), errors)

    def test_adjacent_slots_allowed(self):
        self.write_app(make_app())
        self.write_app(make_app(
            id="20270115-kick-test-b",
            starts_at="2027-01-15T17:00:00+08:00",
            ends_at="2027-01-15T19:00:00+08:00",
        ))
        self.assertEqual(v.validate_repository(self.root), [])

    def test_different_robots_may_overlap(self):
        self.write_app(make_app())
        self.write_app(make_app(id="20270115-kick-test-b", robot="T2-231"))
        self.assertEqual(v.validate_repository(self.root), [])

    def test_cancelled_record_does_not_block_slot(self):
        self.write_app(make_app())
        self.write_app(make_app(
            id="20270115-kick-test-b",
            status="cancelled",
            cancelled_at="2027-01-14T10:00:00+08:00",
            cancel_reason="改期",
        ))
        self.assertEqual(v.validate_repository(self.root), [])

    def test_invalid_record_in_repository_reported(self):
        self.write_app(make_app(robot="T2-000"))
        errors = v.validate_repository(self.root)
        self.assertTrue(any("T2-000" in e for e in errors), errors)


class PullRequestValidationTests(unittest.TestCase):
    def git(self, root, *args):
        result = subprocess.run(
            ["git", "-C", str(root)] + list(args),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if result.returncode != 0:
            raise AssertionError("git %s failed: %s" % (" ".join(args), result.stderr))
        return result.stdout.strip()

    def make_base(self, apps=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "governance").mkdir()
        (root / "applications").mkdir()
        (root / "README.md").write_text("base readme\n", encoding="utf-8")
        (root / "governance" / "people.yml").write_text(PEOPLE_YML, encoding="utf-8")
        (root / "governance" / "robots.yml").write_text(ROBOTS_YML, encoding="utf-8")
        for rel, doc in (apps or {}).items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(dump(doc), encoding="utf-8")
        self.git(root, "init", "-b", "main")
        self.git(root, "config", "user.name", "Validation Test")
        self.git(root, "config", "user.email", "test@example.invalid")
        self.git(root, "add", "-A")
        self.git(root, "commit", "-m", "base")
        return root, self.git(root, "rev-parse", "HEAD")

    def write(self, root, rel, text):
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit_on_branch(self, root, branch, message="test change"):
        self.git(root, "switch", "-c", branch)
        self.git(root, "add", "-A")
        self.git(root, "commit", "-m", message)

    def validate_pr(self, root, base, author="alice", head_ref=None, created=CREATED_AT, now=NOW):
        if head_ref is None:
            head_ref = "apply/%s/20270115-kick-test" % author
        return v.validate_pull_request(
            root,
            author=author,
            head_ref=head_ref,
            base_sha=base,
            pr_created_at=created,
            now=now,
        )

    def assertHasError(self, errors, needle):
        self.assertTrue(any(needle in e for e in errors), "expected %r in %r" % (needle, errors))

    def test_valid_new_application_passes(self):
        root, base = self.make_base()
        self.write(root, APP_PATH, dump(make_app()))
        self.commit_on_branch(root, "apply/alice/20270115-kick-test")
        self.assertEqual(self.validate_pr(root, base), [])

    def test_applicant_must_equal_pr_author(self):
        root, base = self.make_base()
        self.write(root, APP_PATH, dump(make_app()))
        self.commit_on_branch(root, "apply/carol/20270115-kick-test")
        errors = self.validate_pr(root, base, author="carol")
        self.assertHasError(errors, "applicant 必须等于 PR 作者")

    def test_supervisor_must_be_applicant_in_pr(self):
        root, base = self.make_base()
        self.write(root, APP_PATH, dump(make_app(supervisor="bob")))
        self.commit_on_branch(root, "apply/alice/20270115-kick-test")
        errors = self.validate_pr(root, base)
        self.assertHasError(errors, "supervisor 必须等于 applicant")

    def test_branch_naming(self):
        root, base = self.make_base()
        self.write(root, APP_PATH, dump(make_app()))
        self.commit_on_branch(root, "feature/test")
        errors = self.validate_pr(root, base, head_ref="feature/test")
        self.assertHasError(errors, "分支名必须是 apply/alice/20270115-kick-test")

    def test_non_member_cannot_apply(self):
        people = PEOPLE_YML + "  - github: outsider\n    name: Outsider\n    roles: [maintainer]\n"
        root, base = self.make_base()
        (root / "governance" / "people.yml").write_text(people, encoding="utf-8")
        self.git(root, "add", "-A")
        self.git(root, "commit", "-m", "add outsider")
        base = self.git(root, "rev-parse", "HEAD")
        self.write(root, APP_PATH, dump(make_app(applicant="outsider", supervisor="outsider")))
        self.commit_on_branch(root, "apply/outsider/20270115-kick-test")
        errors = self.validate_pr(root, base, author="outsider", head_ref="apply/outsider/20270115-kick-test")
        self.assertHasError(errors, "没有 member 角色")

    def test_lead_time_24_hours(self):
        root, base = self.make_base()
        self.write(root, APP_PATH, dump(make_app()))
        self.commit_on_branch(root, "apply/alice/20270115-kick-test")
        late_created = "2027-01-14T13:00:00Z"  # start is 2027-01-15T06:00Z; only 17h ahead
        late_now = dt.datetime(2027, 1, 14, 14, 0, tzinfo=dt.timezone.utc)
        errors = self.validate_pr(root, base, created=late_created, now=late_now)
        self.assertHasError(errors, "至少晚 24 小时")

    def test_start_must_be_in_future(self):
        root, base = self.make_base()
        self.write(root, APP_PATH, dump(make_app()))
        self.commit_on_branch(root, "apply/alice/20270115-kick-test")
        after_start = dt.datetime(2027, 1, 15, 7, 0, tzinfo=dt.timezone.utc)
        errors = self.validate_pr(root, base, now=after_start)
        self.assertHasError(errors, "starts_at 必须晚于当前时间")

    def test_non_maintainer_cannot_change_readme(self):
        root, base = self.make_base()
        self.write(root, "README.md", "changed readme\n")
        self.commit_on_branch(root, "docs/change")
        errors = self.validate_pr(root, base, author="alice", head_ref="docs/change")
        self.assertHasError(errors, "普通成员只能")

    def test_maintainer_can_change_docs(self):
        root, base = self.make_base()
        self.write(root, "README.md", "changed readme\n")
        self.commit_on_branch(root, "docs/change")
        errors = self.validate_pr(root, base, author="bob", head_ref="docs/change")
        self.assertEqual(errors, [])

    def test_member_application_pr_cannot_bundle_other_files(self):
        root, base = self.make_base()
        self.write(root, APP_PATH, dump(make_app()))
        self.write(root, "README.md", "sneaky\n")
        self.commit_on_branch(root, "apply/alice/20270115-kick-test")
        errors = self.validate_pr(root, base)
        self.assertHasError(errors, "只能修改对应的申请文件")

    def test_only_one_application_per_pr(self):
        root, base = self.make_base()
        self.write(root, APP_PATH, dump(make_app()))
        self.write(root, "applications/2027/01/20270115-kick-test-b.yml", dump(make_app(
            id="20270115-kick-test-b", robot="T2-231"
        )))
        self.commit_on_branch(root, "apply/alice/20270115-kick-test")
        errors = self.validate_pr(root, base)
        self.assertHasError(errors, "只能新增或修改一条申请")

    def test_cannot_modify_someone_elses_application(self):
        root, base = self.make_base({APP_PATH: make_app()})
        changed = make_app(purpose="被别人改掉的用途描述，用来测试权限。")
        self.write(root, APP_PATH, dump(changed))
        self.commit_on_branch(root, "apply/carol/20270115-kick-test")
        errors = self.validate_pr(root, base, author="carol")
        self.assertHasError(errors, "只有原申请人本人")

    def test_owner_can_modify_own_application(self):
        root, base = self.make_base({APP_PATH: make_app()})
        changed = make_app(purpose="申请人自己修改测试步骤，重新提交审核。")
        self.write(root, APP_PATH, dump(changed))
        self.commit_on_branch(root, "apply/alice/20270115-kick-test")
        self.assertEqual(self.validate_pr(root, base), [])

    def test_maintainer_can_modify_another_members_application(self):
        root, base = self.make_base({APP_PATH: make_app()})
        changed = make_app(purpose="管理员根据安全要求修正用途说明后重新提交审核。")
        self.write(root, APP_PATH, dump(changed))
        self.commit_on_branch(root, "apply/bob/20270115-kick-test")
        self.assertEqual(self.validate_pr(root, base, author="bob"), [])

    def test_cannot_change_applicant_field(self):
        root, base = self.make_base({APP_PATH: make_app()})
        changed = make_app(applicant="bob", supervisor="bob")
        self.write(root, APP_PATH, dump(changed))
        self.commit_on_branch(root, "apply/bob/20270115-kick-test")
        errors = self.validate_pr(root, base, author="bob")
        self.assertHasError(errors, "不能更改 applicant")

    def test_cannot_delete_application_file(self):
        root, base = self.make_base({APP_PATH: make_app()})
        self.git(root, "switch", "-c", "apply/alice/20270115-kick-test")
        self.git(root, "rm", APP_PATH)
        self.git(root, "commit", "-m", "delete")
        errors = self.validate_pr(root, base)
        self.assertHasError(errors, "不能删除申请文件")

    def test_cancelled_application_cannot_be_reactivated(self):
        cancelled = make_app(
            status="cancelled",
            cancelled_at="2027-01-01T10:00:00+08:00",
            cancel_reason="取消",
        )
        root, base = self.make_base({APP_PATH: cancelled})
        self.write(root, APP_PATH, dump(make_app()))
        self.commit_on_branch(root, "apply/alice/20270115-kick-test")
        errors = self.validate_pr(root, base)
        self.assertHasError(errors, "不能重新激活")

    def test_cancel_is_not_blocked_by_lead_time(self):
        root, base = self.make_base({APP_PATH: make_app()})
        cancelled = make_app(
            status="cancelled",
            cancelled_at="2027-01-14T10:00:00+08:00",
            cancel_reason="计划变更",
        )
        self.write(root, APP_PATH, dump(cancelled))
        self.commit_on_branch(root, "apply/alice/20270115-kick-test")
        errors = self.validate_pr(
            root,
            base,
            created="2027-01-14T09:00:00Z",
            now=dt.datetime(2027, 1, 14, 10, 0, tzinfo=dt.timezone.utc),
        )
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
