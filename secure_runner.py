"""Explicitly reviewed Docker replay on a dedicated Linux host; no provider calls."""
import os
from pathlib import Path
import re
import secrets
import selectors
import shutil
import subprocess
import tempfile
import time

import evaluation_engine as engine

DOCKER_HOST = "unix:///var/run/docker.sock"
CONTROL_TIMEOUT = 15
RUN_TIMEOUT = 20


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_image(image):
    require(isinstance(image, str) and re.fullmatch(r"sha256:[0-9a-f]{64}", image),
            "Use an exact locally installed image ID (sha256:...)")
    return image


def docker_prefix(config):
    require(os.name == "posix" and os.uname().sysname == "Linux",
            "Docker backend requires a dedicated Linux host")
    binary = shutil.which("docker")
    require(binary is not None, "Docker executable unavailable")
    return [binary, "--config", str(config), "--host", DOCKER_HOST]


def docker_env():
    # No inherited DOCKER_HOST, DOCKER_CONTEXT, credentials or API keys.
    return {"PATH": os.defpath, "LANG": "C.UTF-8"}


def control(prefix, *args):
    return subprocess.run([*prefix, *args], env=docker_env(), stdin=subprocess.DEVNULL,
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=CONTROL_TIMEOUT, check=False)


def create_args(name, directory, image, mode):
    validate_image(image)
    require(mode in ("baseline", "contract"), "Invalid test mode")
    require(re.fullmatch(r"ali-replay-[0-9a-f]{32}", name) is not None, "Container name")
    require(directory.is_absolute() and "," not in str(directory), "Unsafe mount path")
    return ["create", "--name", name, "--pull", "never", "--network", "none",
            "--read-only", "--ipc", "none", "--cap-drop", "ALL", "--security-opt", "no-new-privileges=true",
            "--user", "65534:65534", "--pids-limit", "32", "--memory", "128m",
            "--memory-swap", "128m", "--cpus", "0.5", "--ulimit", "nofile=64:64",
            "--ulimit", "core=0:0", "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=16m",
            "--log-driver", "none", "--mount",
            f"type=bind,source={directory},target=/task,readonly",
            "--workdir", "/task", "--entrypoint", "/usr/local/bin/python",
            image, "-B", "-s", "checks.py", mode]


def attached(prefix, name):
    """Read a bounded pipe on Linux; kill the attach client on overflow/timeout."""
    deadline = time.monotonic() + RUN_TIMEOUT
    data = bytearray()
    timed_out = truncated = False
    with subprocess.Popen([*prefix, "start", "--attach", name], env=docker_env(),
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT) as child:
        with selectors.DefaultSelector() as selector:
            selector.register(child.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not selector.select(remaining):
                    timed_out = True
                    break
                chunk = os.read(child.stdout.fileno(), min(8192, engine.LOG_LIMIT + 1 - len(data)))
                if not chunk:
                    break
                data.extend(chunk)
                if len(data) > engine.LOG_LIMIT:
                    truncated = True
                    break
        if timed_out or truncated:
            child.kill()
        try:
            code = child.wait(timeout=max(0.1, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            timed_out = True
            child.kill()
            code = child.wait()
    return {"attach_code": code, "timed_out": timed_out, "output_truncated": truncated,
            "log": bytes(data[:engine.LOG_LIMIT]).decode("utf-8", errors="replace")}


def run_container(prefix, directory, image, mode):
    name = "ali-replay-" + secrets.token_hex(16)
    start = time.monotonic()
    result = {"mode": mode, "exit_code": None, "timed_out": False,
              "output_truncated": False, "log": "", "infrastructure_ok": False,
              "cleanup_ok": False}
    created = False
    try:
        response = control(prefix, *create_args(name, directory, image, mode))
        if response.returncode != 0:
            result["log"] = "Container creation failed"
            return result
        created = True
        capture = attached(prefix, name)
        result.update(capture)
        if not capture["timed_out"] and not capture["output_truncated"]:
            state = control(prefix, "inspect", "--format",
                            "{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}", name)
            match = re.fullmatch(r"exited ([0-9]+) false", state.stdout.strip())
            if state.returncode == 0 and match:
                result["exit_code"] = int(match.group(1))
                result["infrastructure_ok"] = capture["attach_code"] in (0, result["exit_code"])
        return result
    except (OSError, subprocess.TimeoutExpired):
        result["log"] = "Container infrastructure error"
        return result
    finally:
        # Always attempt removal, including an ambiguous create timeout.
        try:
            cleanup = control(prefix, "rm", "-f", "-v", name)
            result["cleanup_ok"] = cleanup.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            result["cleanup_ok"] = False
        result["container_name"] = name
        result["seconds"] = round(time.monotonic() - start, 6)
        if not created:
            result["infrastructure_ok"] = False


def stage(prefix, files, image):
    results = []
    for mode in ("baseline", "contract"):
        with tempfile.TemporaryDirectory(prefix="ali-docker-") as temp:
            directory = Path(temp) / "task"
            directory.mkdir(mode=0o755)
            engine.write_files(directory, files)
            directory.chmod(0o755)
            for name in files:
                (directory / name).chmod(0o644)
            result = run_container(prefix, directory, image, mode)
            try:
                result["staged_files_unchanged"] = (
                    set(p.name for p in directory.iterdir()) == set(files)
                    and all(engine.read_regular(directory / n) == b for n, b in files.items()))
            except (OSError, ValueError):
                result["staged_files_unchanged"] = False
            results.append(result)
            # Do not start more containers after infrastructure/cleanup failure.
            if not result["cleanup_ok"] or not result["infrastructure_ok"]:
                break
    return results


def replay(task, candidate, image, *, reviewed=False):
    require(reviewed is True, "Manual review and dedicated host required")
    validate_image(image)
    original = engine.load_task(task)
    require(isinstance(candidate, bytes) and 0 < len(candidate) <= engine.LIMIT,
            "Invalid candidate bytes")
    require(candidate != original["fixture.py"], "Unchanged starter")
    repaired = dict(original, **{"fixture.py": candidate})
    with tempfile.TemporaryDirectory(prefix="ali-docker-config-") as config:
        prefix = docker_prefix(Path(config))
        inspected = control(prefix, "image", "inspect", "--format", "{{.Id}} {{json .Config.Volumes}}", image)
        require(inspected.returncode == 0 and inspected.stdout.strip() in (image + " null", image + " {}"),
                "Pinned local image unavailable or declares volumes; no pull attempted")
        before = stage(prefix, original, image)
        ready = len(before) == 2 and all(r["infrastructure_ok"] and r["cleanup_ok"]
                                        and r["staged_files_unchanged"] for r in before)
        starter_ok = ready and engine.expected_result(before[0], 2, True) and engine.expected_result(before[1], 3, False)
        after = stage(prefix, repaired, image) if starter_ok else []
    complete = len(after) == 2 and all(r["infrastructure_ok"] and r["cleanup_ok"]
                                       and r["staged_files_unchanged"] for r in after)
    passed = complete and engine.expected_result(after[0], 2, True) and engine.expected_result(after[1], 3, True)
    return {"schema_version": 1, "task": f"AGENT-{task}", "revision": engine.REVISION,
            "image_id": image, "execution_mode": "reviewed_docker_replay",
            "original_sha256": engine.hashes(original), "repaired_sha256": engine.hashes(repaired),
            "before": before, "after": after, "functional_verdict": "PASS" if passed else "FAIL",
            "original_agent_trace_verified": False, "overall_score": None,
            "registry_updated": False, "limitations": "Docker is not a VM or proof against forged test output; dedicated host and trusted image required."}
