"""Guarded, application-only clean reinstall; no previous application backup."""
import fcntl
import json
import os
from pathlib import Path
import stat
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_ROOT = Path("/mnt/storage/appdata/vendor.jayalakshmi.in")
PROJECT = "vendorjayalakshmiin"
VOLUME = PROJECT + "_postgres_data"
NETWORK = PROJECT + "_default"
CONFIRM = "ERASE VENDOR PORTAL DATA"
FILES = ("docker-compose.yml", "compose.database.yml")


class Refusal(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise Refusal(message)


def docker(*args):
    result = subprocess.run(["docker", *args], cwd=ROOT, capture_output=True,
                            text=True, check=False)
    require(result.returncode == 0, "Docker operation failed: " + " ".join(args[:2]))
    return result.stdout.strip()


def inspect(kind, name):
    values = json.loads(docker(kind, "inspect", name))
    require(len(values) == 1, "Unexpected Docker inspection result")
    return values[0]


def lines(value):
    return set(value.splitlines()) if value else set()


def resources():
    """Read-only discovery, including expected names without ownership labels."""
    project_label = "com.docker.compose.project=" + PROJECT
    ids = lines(docker("ps", "-aq", "--no-trunc", "--filter", "label=" + project_label))
    for line in docker("ps", "-a", "--no-trunc", "--format", "{{.ID}} {{.Names}}").splitlines():
        if not line:
            continue
        cid, name = line.split(maxsplit=1)
        if name.startswith(PROJECT + "-") or name.startswith(PROJECT + "_"):
            ids.add(cid)
    for cid in ids:
        require(all(ch in "0123456789abcdef" for ch in cid) and len(cid) == 64,
                "Unexpected container identifier")
        obj = inspect("container", cid)
        labels = obj.get("Config", {}).get("Labels") or {}
        require(labels.get("com.docker.compose.project") == PROJECT and
                labels.get("com.docker.compose.project.working_dir") == str(ROOT) and
                labels.get("com.docker.compose.service") in {"web", "db"},
                "Container ownership is ambiguous; no deletion performed")
        allowed = {str(ROOT / f) for f in FILES}
        actual = set(labels.get("com.docker.compose.project.config_files", "").split(","))
        require(str(ROOT / FILES[0]) in actual and actual <= allowed,
                "Container configuration paths are ambiguous")
        require(all(m.get("Type") == "volume" and m.get("Name") == VOLUME
                    for m in obj.get("Mounts", [])),
                "Container has unexpected or external mounts")
        require(set(obj.get("NetworkSettings", {}).get("Networks") or {}) <= {NETWORK},
                "Container has unexpected networks")
    volumes = lines(docker("volume", "ls", "-q", "--filter", "label=" + project_label))
    if VOLUME in lines(docker("volume", "ls", "-q")):
        volumes.add(VOLUME)
    require(volumes <= {VOLUME}, "Unexpected project volumes; refusing reset")
    for name in volumes:
        obj = inspect("volume", name)
        labels = obj.get("Labels") or {}
        require(labels.get("com.docker.compose.project") == PROJECT and
                labels.get("com.docker.compose.volume") == "postgres_data" and
                obj.get("Driver") == "local" and not obj.get("Options"),
                "Database volume is external, shared, or ambiguously owned")
        users = lines(docker("ps", "-aq", "--no-trunc", "--filter", "volume=" + name))
        require(users <= ids, "A non-project container uses the database volume")
    networks = lines(docker("network", "ls", "--filter", "label=" + project_label,
                            "--format", "{{.Name}}"))
    if NETWORK in lines(docker("network", "ls", "--format", "{{.Name}}")):
        networks.add(NETWORK)
    require(networks <= {NETWORK}, "Unexpected project networks; refusing reset")
    for name in networks:
        obj = inspect("network", name)
        labels = obj.get("Labels") or {}
        require(labels.get("com.docker.compose.project") == PROJECT and
                labels.get("com.docker.compose.network") == "default" and
                obj.get("Driver") == "bridge" and
                set(obj.get("Containers") or {}) <= ids,
                "Project network is shared or ambiguously owned")
    return ids, volumes, networks


def validate_compose():
    config = json.loads(docker("compose", "-p", PROJECT, "-f", FILES[0],
                               "-f", FILES[1], "config", "--format", "json"))
    require(config.get("name") == PROJECT and
            set(config.get("services", {})) == {"web", "db"} and
            set(config.get("volumes", {})) == {"postgres_data"} and
            set(config.get("networks", {})) == {"default"},
            "Unexpected Compose model; refusing reset")
    volume = config["volumes"]["postgres_data"]
    network = config["networks"]["default"]
    require(volume.get("name") == VOLUME and not volume.get("external") and
            not volume.get("driver_opts") and volume.get("driver", "local") == "local" and
            network.get("name") == NETWORK and not network.get("external") and
            network.get("driver", "bridge") == "bridge",
            "External or nonstandard Compose resources; refusing reset")
    for service, definition in config["services"].items():
        require(not definition.get("volumes_from") and
                not definition.get("network_mode") and
                set(definition.get("networks", {})) <= {"default"},
                "Unexpected service mounts or networks")
        mounts = definition.get("volumes", [])
        if service == "web":
            require(not mounts, "Unexpected web volumes")
        else:
            require(len(mounts) == 1 and mounts[0].get("type") == "volume" and
                    mounts[0].get("source") == "postgres_data" and
                    mounts[0].get("target") == "/var/lib/postgresql/data",
                    "Unexpected database mount")


def reset():
    require(ROOT == EXPECTED_ROOT, "Use the canonical Vendor Portal installation directory")
    require(not any(k.startswith("COMPOSE_") or k in {"DOCKER_HOST", "DOCKER_CONTEXT"}
                    for k in os.environ), "Unset Docker/Compose overrides before clean install")
    require(docker("context", "show") == "default", "Use the local default Docker context")
    for command in ("openssl", "python3", "flock", "ss", "curl"):
        require(shutil.which(command), "Missing install prerequisite: " + command)
    docker("info")
    docker("compose", "version")
    for name in (*FILES, "install.sh"):
        p = ROOT / name
        require(p.is_file() and not p.is_symlink(), "Missing or unsafe deployment file")
    env = ROOT / ".env"
    require(not env.is_symlink() and (not env.exists() or env.is_file()),
            "Unsafe existing environment file")
    lock = ROOT / ".deployment.lock"
    fd = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as guard:
        require(stat.S_ISREG(os.fstat(guard.fileno()).st_mode), "Unsafe deployment lock")
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        before = resources()
        if env.exists() or any(before):
            require(env.exists(), "Orphaned project state without .env; review manually")
            validate_compose()
            print("WARNING: this permanently erases Vendor Portal database, accounts, "
                  "products, photos and .env credentials. NO APPLICATION BACKUP is created. "
                  "The Git checkout, existing backups and Mailcow infrastructure are retained.",
                  flush=True)
            if input("Type " + CONFIRM + " to continue: ") != CONFIRM:
                print("Clean install cancelled; existing application state unchanged.")
                return False
            require(resources() == before, "Project resources changed; rerun after review")
            ids, volumes, networks = before
            for cid in sorted(ids):
                docker("container", "rm", "-f", cid)
            for name in sorted(volumes):
                docker("volume", "rm", name)
            for name in sorted(networks):
                docker("network", "rm", name)
            require(not any(resources()), "Project resources remain; fresh install not started")
            env.unlink()
        else:
            print("No previous Vendor Portal state; starting normal first installation.")
    # The fresh installer and its migration helper take their existing locks.
    # Release the reset lock first; install.sh uses noclobber for .env.
    require(not env.exists() and not env.is_symlink(), "New configuration appeared; refusing install")
    return True


def main():
    try:
        if reset():
            os.execv("/bin/bash", ["bash", str(ROOT / "install.sh")])
    except (OSError, ValueError, KeyError, TypeError, EOFError, Refusal) as exc:
        print("Clean install refused/failed; fresh install not started. " +
              (str(exc) if isinstance(exc, Refusal) else type(exc).__name__), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
