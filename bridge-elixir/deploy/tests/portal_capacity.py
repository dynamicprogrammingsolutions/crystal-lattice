"""One-second cgroup samples on a disposable Linux host during portal qualification."""

import json
from pathlib import Path
import subprocess
import time


def values(path):
    return {
        k: int(v)
        for k, v, *_ in (line.split() for line in Path(path).read_text().splitlines())
        if v.isdigit()
    }


def groups():
    ids = subprocess.check_output(["docker", "ps", "-q"], text=True).split()
    for row in json.loads(subprocess.check_output(["docker", "inspect", *ids])):
        name = row["Config"]["Labels"].get("com.docker.compose.service")
        if not name:
            continue
        pid = row["State"]["Pid"]
        directory = Path("/sys/fs/cgroup") / Path(
            f"/proc/{pid}/cgroup"
        ).read_text().strip().split("::")[1].lstrip("/")
        yield name, directory, row["RestartCount"]


def sample(containers):
    mem = values("/proc/meminfo")
    vm = values("/proc/vmstat")
    stats = {
        "available_kib": mem["MemAvailable:"],
        "oom": vm["oom_kill"],
        "swap_in": vm["pswpin"],
        "swap_out": vm["pswpout"],
        "swap_total_kib": mem["SwapTotal:"],
        "swap_free_kib": mem["SwapFree:"],
    }
    for line in Path("/proc/pressure/memory").read_text().splitlines():
        stats[line.split()[0] + "_stall_us"] = int(line.split("total=")[1])
    for name, path, restarts in containers:
        memory = values(path / "memory.stat")
        stats[name + "_anon"] = memory["anon"]
        stats[name + "_working"] = (
            int((path / "memory.current").read_text()) - memory["inactive_file"]
        )
        stats[name + "_peak"] = int((path / "memory.peak").read_text())
        stats[name + "_restarts"] = restarts
    return stats


def main():
    containers = list(groups())
    samples = []
    for i in range(300):
        samples.append(sample(containers))
        if Path("/tmp/cl-portal-finish").exists():
            break
        time.sleep(1)
    samples.append(sample(list(groups())))
    print(
        json.dumps(
            {
                key: [
                    samples[0][key],
                    min(r[key] for r in samples),
                    max(r[key] for r in samples),
                    samples[-1][key],
                ]
                for key in samples[0]
            }
            | {"sample_count": len(samples)}
        )
    )


if __name__ == "__main__":
    main()
