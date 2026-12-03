"""Build isolated compatibility copies and test them; never change Git or AWS state."""

import argparse
from datetime import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile


DISPATCH_FILES = {
    "backend/nrt_backend/lambdas/source_dispatch/handler.py",
    "backend/nrt_backend/lambdas/source_dispatch/repository.py",
    "backend/tests/test_source_dispatch_handler.py",
    "backend/tests/test_source_dispatch_repository.py",
    "docs/content-item-ingestion.md",
    "infra/ingestion/ingestion.yaml",
}
EXPLANATION_FILES = {
    "backend/nrt_backend/recommendations/service.py",
    "backend/tests/test_recommendations_service.py",
    "backend/tests/test_semantic_relevance.py",
}


def normalized(data):
    return data.replace(b"\r\n", b"\n")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run_check(command, folder, log, environment):
    result = subprocess.run(command, cwd=folder, env=environment, capture_output=True, text=True)
    output = result.stdout + result.stderr
    log.write_text(output, encoding="utf-8")
    return {"exit_code": result.returncode, "log": str(log),
            "tests": int(re.search(r"Ran (\d+) tests", output)[1]) if re.search(r"Ran (\d+) tests", output) else None,
            "skipped": int(re.search(r"skipped=(\d+)", output)[1]) if re.search(r"skipped=(\d+)", output) else 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dispatch-worktree", type=Path, required=True)
    parser.add_argument("--explanations-worktree", type=Path, required=True)
    parser.add_argument("--use-disposable-test-database", action="store_true",
                        help="Explicitly confirm NRT_TEST_DATABASE_URL is a disposable test DB")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    # Siblings were prepared against this pinned base. HEAD changes when costs
    # are committed; it must not redefine the sibling comparison baseline.
    base_sha = "db6c7497f8e116287771229707ada989521aa29c"
    cost_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    archive = zipfile.ZipFile(io.BytesIO(subprocess.check_output(["git", "archive", "--format=zip", base_sha], cwd=root)))
    baseline = {name: archive.read(name) for name in archive.namelist() if not name.endswith("/")}
    for folder, allowed in ((args.dispatch_worktree, DISPATCH_FILES), (args.explanations_worktree, EXPLANATION_FILES)):
        changed = {name for name, data in baseline.items()
                   if not (folder / name).is_file() or normalized((folder / name).read_bytes()) != normalized(data)}
        if changed != allowed:
            raise RuntimeError(f"Unexpected sibling changes at {folder}: missing={allowed - changed}, additional={changed - allowed}")

    output = root / "dist" / ("cost-compatibility-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    output.mkdir(parents=True, exist_ok=False)
    inputs = {}

    def read_input(folder, name):
        path = folder / name
        data = path.read_bytes()
        inputs[str(path)] = sha(data)
        return data

    def write(folder, name, data):
        target = folder / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    cost = output / "cost-only"
    # Include newly committed cost files as well as uncommitted handoff files.
    names = set(subprocess.check_output(["git", "ls-files", "-z"], cwd=root).decode().strip("\0").split("\0"))
    names.update(subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=root).decode().strip("\0").split("\0"))
    for name in sorted(names):
        if name and (root / name).is_file():
            write(cost, name, read_input(root, name))

    dispatch = output / "cost-and-dispatch"
    shutil.copytree(cost, dispatch)
    for name in DISPATCH_FILES - {"infra/ingestion/ingestion.yaml", "docs/content-item-ingestion.md"}:
        write(dispatch, name, read_input(args.dispatch_worktree, name))
    name = "backend/tests/test_source_dispatch_infrastructure.py"
    write(dispatch, name, read_input(args.dispatch_worktree, name))
    for path in (args.dispatch_worktree / "docs/features/source-dispatch-resume").glob("*.md"):
        name = path.relative_to(args.dispatch_worktree).as_posix()
        write(dispatch, name, read_input(args.dispatch_worktree, name))

    # Reconcile the one template overlap explicitly; all pause conditions stay intact.
    name = "infra/ingestion/ingestion.yaml"
    sibling = normalized(read_input(args.dispatch_worktree, name))
    expected = normalized(baseline[name]).replace(b"source_dispatch.handler.handler\n      Timeout: 60", b"source_dispatch.handler.handler\n      Timeout: 240")
    if sibling != expected:
        raise RuntimeError("Dispatch template changes exceed the expected timeout-only adjustment")
    target = dispatch / name
    template = normalized(target.read_bytes())
    needle = b"source_dispatch.handler.handler\n      Timeout: 60"
    if template.count(needle) != 1:
        raise RuntimeError("Cannot identify the cost template's dispatcher timeout")
    target.write_bytes(template.replace(needle, needle.replace(b"60", b"240")))

    # Reconcile the shared ingestion document without replacing cost/pause guidance.
    name = "docs/content-item-ingestion.md"
    sibling = normalized(read_input(args.dispatch_worktree, name)).decode()
    heading = "## Manual health refresh\n"
    old = normalized(baseline[name]).decode()
    if sibling.split(heading)[0] != old.split(heading)[0]:
        raise RuntimeError("Unexpected Dispatch documentation edits outside manual refresh")
    target = dispatch / name
    current = normalized(target.read_bytes()).decode()
    pause = current.split(heading)[1].split("After deployment, an operator")[0]
    target.write_text(current.split(heading)[0] + heading + pause + sibling.split(heading)[1], encoding="utf-8")

    combined = output / "all-three"
    shutil.copytree(dispatch, combined)
    for name in EXPLANATION_FILES:
        write(combined, name, read_input(args.explanations_worktree, name))
    for path in (args.explanations_worktree / "docs/features/recommendation-time-explanations").glob("*.md"):
        name = path.relative_to(args.explanations_worktree).as_posix()
        write(combined, name, read_input(args.explanations_worktree, name))
    # Resolve the explanation owner's documented API example follow-up in the copy.
    target = combined / "docs/api-contracts.md"
    text = target.read_text(encoding="utf-8")
    old_reason = "Recent item that fits your 20-minute window."
    if text.count(old_reason) != 1:
        raise RuntimeError("Cannot identify recommendation API example")
    text = text.replace(old_reason, old_reason + " Estimated duration: 5 minutes; available: 20 minutes.")
    marker = "When the authenticated user has no Content Items"
    if text.count(marker) != 1:
        raise RuntimeError("Cannot identify recommendation explanation documentation position")
    text = text.replace(marker, "Over-window duration estimates remain eligible; baseline reasons describe them as exceeding the available window.\n\n" + marker)
    target.write_text(text, encoding="utf-8")

    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    if args.use_disposable_test_database:
        if not environment.get("NRT_TEST_DATABASE_URL"):
            raise RuntimeError("A confirmed disposable NRT_TEST_DATABASE_URL is required")
    else:
        environment.pop("NRT_TEST_DATABASE_URL", None)
    results = {}
    for folder in (cost, dispatch, combined):
        environment["PYTHONPATH"] = str(folder / "backend")
        check = run_check([sys.executable, "-m", "unittest", "discover", "-s", "backend/tests", "-v"],
                          folder, output / (folder.name + "-tests.log"), environment)
        linter = Path(sys.executable).parent / ("cfn-lint.exe" if os.name == "nt" else "cfn-lint")
        lint = run_check([str(linter), "infra/ingestion/ingestion.yaml"],
                         folder, output / (folder.name + "-cfn-lint.log"), environment)
        results[folder.name] = {"backend": check, "cfn_lint": lint}
        print(folder.name, json.dumps(results[folder.name]), flush=True)
    changed_inputs = [path for path, digest in inputs.items() if sha(Path(path).read_bytes()) != digest]
    manifest = {"base": base_sha, "cost_head": cost_head, "inputs": inputs, "changed_inputs_during_check": changed_inputs,
                "postgres_opt_in": args.use_disposable_test_database, "results": results}
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("Manifest:", output / "manifest.json")
    return int(bool(changed_inputs) or any(check["exit_code"] for result in results.values() for check in result.values()))


if __name__ == "__main__":
    sys.exit(main())
