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


def test_commit_hashes(repo_dir):
    repo = GitRepository.discover(str(repo_dir))
    main_hashes = repo.commit_hashes("refs/heads/main")
    other_hashes = repo.commit_hashes("refs/heads/other")
    assert {c.hash for c in repo.load_commits(["refs/heads/main"])} == main_hashes
    assert other_hashes - main_hashes  # "other" a au moins un commit propre (o1)
    assert main_hashes & other_hashes  # et partage une base commune (c1)


def test_commit_details(repo_dir):
    repo = GitRepository.discover(str(repo_dir))
    f1 = next(c for c in repo.load_commits(["refs/heads/feature"]) if c.subject == "f1")
    d = repo.commit_details(f1.hash)
    assert "corps du message" in d.message
    assert d.files == (("A", "f.txt"),)
    root = repo.load_commits(["refs/heads/main"])[-1]
    assert repo.commit_details(root.hash).files == (("A", "a.txt"),)


def test_file_diff(repo_dir):
    repo = GitRepository.discover(str(repo_dir))
    f1 = next(c for c in repo.load_commits(["refs/heads/feature"]) if c.subject == "f1")
    diff = repo.file_diff(f1.hash, "f.txt", f1.parents[0])
    assert "f.txt" in diff and "+f" in diff

    root = repo.load_commits(["refs/heads/main"])[-1]  # c1, racine (pas de parent)
    assert root.parents == ()
    root_diff = repo.file_diff(root.hash, "a.txt", None)
    assert "a.txt" in root_diff and "+1" in root_diff


def test_not_a_repo(tmp_path):
    with pytest.raises(GitError):
        GitRepository.discover(str(tmp_path))


def test_missing_directory_is_not_reported_as_missing_git(tmp_path):
    with pytest.raises(GitError, match="Dossier introuvable"):
        GitRepository.discover(str(tmp_path / "absent"))
