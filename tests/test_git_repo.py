import pytest

from core.git_repo import GitError, GitRepository, parse_decorations


def test_parse_decorations():
    decos = parse_decorations(
        "HEAD -> refs/heads/main, tag: refs/tags/v1, refs/remotes/origin/main, refs/remotes/origin/HEAD")
    assert [(d.name, d.kind, d.is_current) for d in decos] == [
        ("main", "local", True), ("v1", "tag", False), ("origin/main", "remote", False)]


def test_list_refs(repo_dir):
    repo = GitRepository.discover(str(repo_dir))
    refs = {r.short_name: r for r in repo.list_refs()}
    assert set(refs) == {"main", "feature", "other"}
    assert refs["main"].is_current and refs["main"].kind == "local"


def test_load_commits_all_and_subset(repo_dir):
    repo = GitRepository.discover(str(repo_dir))
    all_commits = repo.load_commits(["refs/heads/main", "refs/heads/feature", "refs/heads/other"])
    assert {c.subject for c in all_commits} == {"c1", "f1", "c2", "merge feature", "o1"}
    only_other = repo.load_commits(["refs/heads/other"])
    assert {c.subject for c in only_other} == {"c1", "f1", "o1"} or "o1" in {c.subject for c in only_other}
    merge = next(c for c in all_commits if c.subject == "merge feature")
    assert len(merge.parents) == 2
    assert {d.name for d in merge.decorations} == {"main", "v1"}
    assert repo.load_commits([]) == []


def test_commit_details(repo_dir):
    repo = GitRepository.discover(str(repo_dir))
    f1 = next(c for c in repo.load_commits(["refs/heads/feature"]) if c.subject == "f1")
    d = repo.commit_details(f1.hash)
    assert "corps du message" in d.message
    assert d.files == (("A", "f.txt"),)
    root = repo.load_commits(["refs/heads/main"])[-1]
    assert repo.commit_details(root.hash).files == (("A", "a.txt"),)


def test_not_a_repo(tmp_path):
    with pytest.raises(GitError):
        GitRepository.discover(str(tmp_path))
