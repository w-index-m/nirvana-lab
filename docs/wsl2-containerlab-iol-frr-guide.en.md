# Running Cisco IOL and FRR with WSL2 and containerlab: a step-by-step guide with a record sheet

This guide takes one Windows PC from nothing to a working lab: WSL2, then containerlab inside it, then one Cisco IOL router and one FRR router joined by OSPF.

Every step ends with a **record box**. Write down where the steps did not go as written, the errors you saw, and how you fixed them. Those notes become the material for a later write-up of where this setup trips people up.

> **Nobody has run this guide end to end yet.** It was put together on 2026-12-31 from the official documentation sources (Microsoft WSL, containerlab, WSL-Containerlab, vrnetlab and FRR). The authoring environment has neither Windows nor containerlab, so the only command actually run was the topology check (`make check`). Anything not verified is marked **(unverified)**.

## The big picture

```mermaid
flowchart LR
  subgraph win["Windows 10 / 11"]
    wt["Windows Terminal"]
  end
  subgraph wsl["Linux in WSL2 (Containerlab distro)"]
    dk["Docker"]
    clab["containerlab"]
    subgraph lab["Lab iol-frr (management 172.30.37.0/24)"]
      r1["r1<br/>Cisco IOL<br/>172.30.37.11"]
      f1["f1<br/>FRR<br/>172.30.37.12"]
      r1 -- "Ethernet0/1 ⇄ eth1<br/>10.0.12.0/24  OSPF" --- f1
    end
    clab --> dk --> lab
  end
  wt -- "wsl -d Containerlab" --> clab
```

- **Windows** only provides the terminal window.
- **WSL2** is a small Linux that runs inside Windows. The whole lab runs in it.
- **Docker** runs containers (small boxes). Both IOL and FRR run as containers.
- **containerlab** reads a topology file (`*.clab.yml`), starts the containers and wires them together as the file says.

## The steps

| # | What you do | Where you type | Rough time (unverified) |
| --- | --- | --- | --- |
| 0 | Pre-checks (Windows version, virtualization, memory) | Windows | 10 min |
| 1 | Install or update WSL | PowerShell (admin) | 15 min + reboot |
| 2 | Install the Containerlab WSL distro | Windows | 10 min |
| 3 | Turn off Docker Desktop integration (only if you use it) | Docker Desktop | 5 min |
| 4 | Decide how much memory and CPU WSL gets | Windows | 5 min |
| 5 | Check that Docker and containerlab work | WSL | 5 min |
| 6 | Put the lab files in WSL | WSL | 5 min |
| 7 | Practise on an FRR-only lab | WSL | 10 min |
| 8 | Build the Cisco IOL image | Windows + WSL | 30 min |
| 9 | Bring up the IOL + FRR two-node lab and check it | WSL | 15 min |
| 10 | Clean up | WSL | 5 min |

You can do everything up to step 7 without Cisco IOL.

## What you need

| Item | Details | Notes |
| --- | --- | --- |
| Windows 10 or 11 | A version that runs WSL2 | IOL and FRR are container-based, so Windows 10 is fine. VM-based devices need Windows 11 (per WSL-Containerlab) |
| CPU virtualization | Intel VT-x or AMD-V (SVM) enabled in BIOS/UEFI | WSL2 will not run without it |
| Memory | 16 GB or more is comfortable | Each IOL node needs at least 768 MB and 1 vCPU (per containerlab) |
| Free disk | Tens of GB (a guess, unverified) | The WSL virtual disk grows as you use it |
| Cisco IOL files | Obtained with your CML (Cisco Modeling Labs) subscription | **Do not use files found on the internet.** IOL is for testing only; don't share the image or push it to a public registry |
| Internet access | GitHub and quay.io (FRR image) reachable | If your network uses a proxy, you can set it during the first-run setup in step 2 |

## How to fill in the record boxes

Each record box has five fields. For a step that just worked, "OK" and the time are enough.

| Field | What to write |
| --- | --- |
| When | Time you started |
| Result | OK / NG / stopped part way |
| What happened | Paste any error exactly as shown, or name the screenshot file |
| How you fixed it | Pages you read, commands you ran, settings you changed |
| Time taken | Including time spent stuck |

---

## Step 0: Pre-checks

**What you do:** Make sure the PC can run WSL2.

1. Windows version: press `Windows key + R`, type `winver`, press Enter.
2. Virtualization: Task Manager (`Ctrl + Shift + Esc`) → Performance → CPU, and look for **"Virtualization: Enabled"** at the bottom right.
3. Memory: the Memory page on the same screen.

**Success looks like:** Windows 10 or 11, and "Virtualization: Enabled".

**If it is not enabled:** Restart into the BIOS/UEFI setup and enable Intel VT-x (Intel Virtualization Technology) or SVM (AMD-V). How to get there depends on the PC maker.

**Record box**

| When | Result | What happened | How you fixed it | Time taken |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

Notes (Windows version / memory / CPU):

&nbsp;

---

## Step 1: Install or update WSL

**What you do:** Install WSL2 itself and bring it up to date. The Containerlab distro needs **WSL 2.4.4 or later**.

Right-click Start → "Terminal (Admin)" or "Windows PowerShell (Admin)", then type:

```powershell
wsl --install
```

- If WSL was not installed, **restart** the PC afterwards.
- If it is already installed, you only see help text. Move on.
- If it hangs at 0.0%, Microsoft suggests `wsl --install --web-download -d Debian` (unverified).

After the restart, update and check the version:

```powershell
wsl --update
wsl --version
```

**Success looks like:** `WSL version: 2.4.4.0` or later.

On older Windows 10 builds where `wsl --install` is not available, follow Microsoft's "Manual installation steps for older versions of WSL" and enable two features with `dism.exe` (the containerlab docs repeat these steps).

**Record box**

| When | Result | What happened | How you fixed it | Time taken |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

Notes (output of `wsl --version`):

&nbsp;

---

## Step 2: Install the Containerlab WSL distro

**What you do:** Install "WSL-Containerlab", a WSL distribution made by the containerlab team. Docker and containerlab come preinstalled, which saves work, and the official containerlab docs recommend it.

1. Open the [WSL-Containerlab releases page](https://github.com/srl-labs/wsl-containerlab/releases/latest) and download the `.wsl` file (the docs call it `clab.wsl`).
2. **Double-click** the downloaded file, or run this in PowerShell (adjust the path):

    ```powershell
    wsl --install --from-file C:\Users\<you>\Downloads\clab.wsl
    ```

3. Open it from "Containerlab" in the Start menu, or with:

    ```powershell
    wsl -d Containerlab
    ```

4. **First run only**, a setup screen appears:
    - Choose the shell (zsh or bash) and the prompt style
    - Choose whether to install the Fira Code font (recommended in the docs)
    - Set a proxy here if you have one
    - Your Windows SSH keys are copied into WSL (or new ones are generated)
5. Close Windows Terminal and open it again so the new appearance settings load.

The default user and password are `clab` / `clab`. To rerun the first-run setup, type `/etc/oobe.sh` inside WSL.

**Success looks like:** A "Containerlab" tab appears in Windows Terminal and opens a Linux prompt. In PowerShell, `wsl -l -v` lists `Containerlab` with `VERSION 2`.

**Alternative (without the dedicated distro):** Use a Debian WSL and install Docker and containerlab with the official script. This is also an official route.

```powershell
wsl --install -d Debian
```

```bash
# inside Debian
sudo apt update && sudo apt -y install curl
curl -sL https://containerlab.dev/setup | sudo -E bash -s "all"
```

**Record box**

| When | Result | What happened | How you fixed it | Time taken |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

Notes (file name and version you downloaded / shell you chose / proxy or not):

&nbsp;

---

## Step 3: Turn off Docker Desktop integration (only if you use Docker Desktop)

**What you do:** If Docker Desktop is installed on Windows, it clashes with the Docker inside this WSL distro and containerlab will not work. Turn off its integration with the Containerlab distro only.

1. Open Docker Desktop and click the gear icon (Settings).
2. Go to Resources → WSL integration.
3. Turn **off** integration for "Containerlab".

Skip this step if you don't have Docker Desktop.

**Success looks like:** Containerlab shows as off in the integration list.

**Record box**

| When | Result | What happened | How you fixed it | Time taken |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

&nbsp;

---

## Step 4: Decide how much memory and CPU WSL gets

**What you do:** By default WSL2 takes 50% of Windows memory and all CPUs (per Microsoft). Two nodes should be fine with the defaults, but if Windows gets sluggish, set limits.

Type `%UserProfile%` in the Explorer address bar and create a file named `.wslconfig` there (in Notepad, save with "Save as type: All files" so it doesn't become `.wslconfig.txt`).

```ini
[wsl2]
memory=8GB
processors=4
```

Then stop WSL from PowerShell. Microsoft says to wait about **8 seconds** after it stops before reopening, for the setting to apply.

```powershell
wsl --shutdown
```

Reopen WSL and check:

```bash
free -h
nproc
```

**Success looks like:** `free -h` shows a Mem total of about 8 GB, and `nproc` prints 4.

**Record box**

| When | Result | What happened | How you fixed it | Time taken |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

Notes (memory and CPU you chose):

&nbsp;

---

## Step 5: Check that Docker and containerlab work

**What you do:** Confirm the tools are there. From here on, type in the **WSL terminal**.

```bash
docker version
clab version
```

If you get `permission denied`, add `sudo` in front and try again.

**Success looks like:** `docker version` shows both Client and Server, and `clab version` prints a version number.

Also check the tools used to fetch the lab files, and install any that are missing (whether the dedicated distro ships them is unverified):

```bash
git --version
make --version
python3 --version
# if anything is missing
sudo apt update && sudo apt -y install git make python3
```

**Record box**

| When | Result | What happened | How you fixed it | Time taken |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

Notes (docker and containerlab versions):

&nbsp;

---

## Step 6: Put the lab files in WSL

**What you do:** Clone this repository (nirvana-lab) into your WSL home (`~`). **Always keep the files on the WSL side.** Under `/mnt/c/...` (the Windows side) things are slow and file permissions get mixed up.

```bash
cd ~
git clone https://github.com/w-index-m/nirvana-lab.git
cd ~/nirvana-lab/iac/ai-command-lab
make check
```

`make check` only checks how the topology files are written. It starts nothing and needs no sudo.

**Success looks like:** One `OK(...)` line per topology file, listing the lab name, device count, link count and management network.

If the repository is private and you are asked to sign in, authenticate to GitHub first (for example `gh auth login`) and try again.

**Record box**

| When | Result | What happened | How you fixed it | Time taken |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

&nbsp;

---

## Step 7: Practise on an FRR-only lab

**What you do:** Go through bring up → check → clean up once, on a triangle of three FRR routers that needs no Cisco image. The FRR image downloads automatically the first time.

```text
   f1 ──── f2
     \    /
      \  /
       f3        all three in OSPF area 0
```

```bash
cd ~/nirvana-lab/iac/ai-command-lab
make up TOPO=frr-triangle.clab.yml
```

`make up` runs `sudo containerlab deploy`, so enter your WSL user's password when asked (`clab` by default on the dedicated distro). It ends by printing the device list.

Check the OSPF neighbours (wait 30 seconds to a minute first):

```bash
docker exec -it clab-frr-triangle-f1 vtysh -c "show ip ospf neighbor"
```

**Success looks like:** The two neighbours are listed in the `Full` state.

Clean up when done:

```bash
make down TOPO=frr-triangle.clab.yml
```

**Record box**

| When | Result | What happened | How you fixed it | Time taken |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

Notes (paste the `show ip ospf neighbor` output):

&nbsp;

---

## Step 8: Build the Cisco IOL image

**What you do:** Take the IOL files out of CML and turn them into a Docker image with a tool called vrnetlab.

```mermaid
flowchart LR
  iso["CML refplat ISO<br/>(from your subscription)"] -- "take out the IOL file" --> vr["vrnetlab<br/>cisco/iol"]
  vr -- "make IMAGE=… docker-build" --> img["Docker image<br/>vrnetlab/cisco_iol:17.18.02"]
  img --> clab["used by containerlab"]
```

### 8-1. About the licence

- Use IOL **obtained with your CML subscription (Personal or similar)**. Do not use files found on the internet.
- IOL is for testing only and does not run on real hardware. Don't share the image you build or push it to a public registry.

### 8-2. Take the IOL file out of CML

It is in the CML refplat (reference platform ISO). The layout depends on the CML version (vrnetlab `cisco/iol/README.md`, checked 2026-12-31).

| CML version | Router (IOL) file | Switch (IOL-L2) file | Name to use in vrnetlab | Resulting image tag |
| --- | --- | --- | --- | --- |
| 2.10 and later | `iol-xe-17-18-02.tar.gz` | `ioll2-xe-17-18-02.tar.gz` | **Unchanged** (keep the name) | `17.18.02` / `L2-17.18.02` |
| 2.9 and earlier | `x86_64_crb_linux-adventerprisek9-ms` | `x86_64_crb_linux_l2-adventerprisek9-ms` | `cisco_iol-17.12.01.bin` / `cisco_iol-L2-17.12.01.bin` | `17.12.01` / `L2-17.12.01` |

- Match the version number (17.18.02 and so on) to the file names in your ISO.
- The two-node lab in this guide uses **only the router image**.
- On Windows, double-click the ISO to open it. Copy the file out to somewhere like your Downloads folder.
- vrnetlab lists "Cisco licensing and the required `.iourc` file" as a prerequisite. For 2.10 and later it is extracted from the archive automatically. How to provide `.iourc` for 2.9 and earlier is not described (unverified).

### 8-3. Build the image with vrnetlab

Type in the WSL terminal. Replace `<you>` with your Windows user name.

```bash
cd ~
git clone https://github.com/srl-labs/vrnetlab.git
cd ~/vrnetlab/cisco/iol
cp /mnt/c/Users/<you>/Downloads/iol-xe-17-18-02.tar.gz .
make IMAGE=iol-xe-17-18-02.tar.gz docker-build
docker images | grep cisco_iol
```

For CML 2.9 and earlier, rename the file as you copy it, then build:

```bash
cp /mnt/c/Users/<you>/Downloads/x86_64_crb_linux-adventerprisek9-ms ./cisco_iol-17.12.01.bin
make IMAGE=cisco_iol-17.12.01.bin docker-build
```

**Success looks like:** `docker images` shows a line like:

```text
vrnetlab/cisco_iol   17.18.02   ...
```

That `17.18.02` is the **tag** you use in the next step.

**Record box**

| When | Result | What happened | How you fixed it | Time taken |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

Notes (CML version / file name used / resulting tag):

&nbsp;

---

## Step 9: Bring up the IOL + FRR two-node lab and check it

**What you do:** Connect IOL router r1 and FRR router f1 with one cable, and check that each sees the other's loopback over OSPF. The topology file is [`iac/ai-command-lab/iol-frr.clab.yml`](../iac/ai-command-lab/iol-frr.clab.yml).

```text
  ┌──────────────┐  Ethernet0/1      eth1  ┌──────────────┐
  │ r1  Cisco IOL│ 10.0.12.1 ───── 10.0.12.2│ f1  FRR      │
  │ Lo0 1.1.1.1  │       OSPF area 0        │ lo  2.2.2.2  │
  └──────────────┘                          └──────────────┘
   mgmt 172.30.37.11                         mgmt 172.30.37.12
```

| Node | Kind | Management IP | How to log in | Loopback |
| --- | --- | --- | --- | --- |
| r1 | Cisco IOL | 172.30.37.11 | `ssh admin@172.30.37.11` (password `admin`) | 1.1.1.1/32 |
| f1 | FRR | 172.30.37.12 | `ssh admin@172.30.37.12` (password `admin`, opens vtysh) | 2.2.2.2/32 |

### 9-1. Bring it up

Pass the image name you built in step 8 as `IOL_IMAGE=`.

```bash
cd ~/nirvana-lab/iac/ai-command-lab
make up TOPO=iol-frr.clab.yml IOL_IMAGE=vrnetlab/cisco_iol:17.18.02
```

**Success looks like:** The device list at the end shows two rows, r1 and f1.

### 9-2. Check on the IOL side

IOL takes a little while to boot (how long is unverified; wait a minute or two).

```bash
ssh admin@172.30.37.11
```

```text
show ip interface brief
show ip ospf neighbor
show ip route ospf
ping 2.2.2.2 source Loopback0
exit
```

**Success looks like:**

| Command | What to look for |
| --- | --- |
| `show ip interface brief` | Ethernet0/1 at 10.0.12.1, up / up |
| `show ip ospf neighbor` | Neighbor ID 2.2.2.2 in `FULL` |
| `show ip route ospf` | `O 2.2.2.2 [110/…] via 10.0.12.2` |
| `ping 2.2.2.2 source Loopback0` | `!!!!!` (100 percent success) |

### 9-3. Check on the FRR side

```bash
ssh admin@172.30.37.12
```

```text
show ip ospf neighbor
show ip route
exit
```

Run ping from the Linux side of the FRR container:

```bash
docker exec clab-iol-frr-f1 ping -c 3 -I 2.2.2.2 1.1.1.1
```

**Success looks like:** `show ip ospf neighbor` shows 1.1.1.1 in `Full`, `show ip route` shows `O>* 1.1.1.1/32`, and ping reports `3 received`.

**Record box**

| When | Result | What happened | How you fixed it | Time taken |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

Notes (paste r1's `show ip ospf neighbor` and f1's `show ip route`):

&nbsp;

---

## Step 10: Clean up

```bash
cd ~/nirvana-lab/iac/ai-command-lab
make down TOPO=iol-frr.clab.yml IOL_IMAGE=vrnetlab/cisco_iol:17.18.02
```

containerlab reads the topology file again when cleaning up, so pass the same `IOL_IMAGE=` as when you brought it up.

To stop WSL entirely, run this in PowerShell:

```powershell
wsl --shutdown
```

**Success looks like:** `docker ps` shows no containers starting with `clab-iol-frr-`.

**Record box**

| When | Result | What happened | How you fixed it | Time taken |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

&nbsp;

---

## When things go wrong (cautions from the official docs)

These come from the official documentation and from the care taken when building this repository's templates. **None of them has been reproduced.** If one happens, write it in that step's record box.

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| WSL won't start / virtualization error | Virtualization disabled in BIOS/UEFI | Back to step 0 |
| The `.wsl` file won't open | WSL older than 2.4.4 | `wsl --update` |
| "Nested virtualization is not supported" | Windows 10, or WSL nested virtualization turned off | Should not matter for IOL and FRR (container-based), so carry on (unverified). For VM-based devices use Windows 11: WSL Settings → Optional features → Enable nested virtualization |
| containerlab can't reach Docker | Docker Desktop integration is on | Step 3 |
| `make up` tries to pull the IOL image and fails | The `IOL_IMAGE=` tag differs from the image you built | Pass the tag exactly as `docker images \| grep cisco_iol` shows it |
| OSPF stays in `EXSTART` / `ExStart` | Link MTU doesn't match IOL (1500) | The template sets `mtu: 1500` on the link. Add the same line to your own topologies |
| Config file edits don't take effect | startup-config only applies on the first boot | `make down` then `make up` (or `make reset`) |
| `ssh` says `REMOTE HOST IDENTIFICATION HAS CHANGED` | Rebuilding the lab gives the node a new key | Run `ssh-keygen -R 172.30.37.11`, then connect again |
| The management IPs clash with your office network or VPN | The management network (172.30.37.0/24) overlaps | Change `ipv4-subnet` under `mgmt` and the `mgmt-ipv4` values to a free range |
| Windows apps (TeraTerm etc.) can't reach the management IPs | The management network lives inside WSL | `ssh` from the WSL terminal. To reach them from Windows, WSL-Containerlab describes adding a static route on Windows (unverified) |
| The lab has stopped after a while | WSL stops when all its terminals are closed | Keep one terminal open while you use the lab |
| Very slow | Files are under `/mnt/c` | Keep them under `~` as in step 6 |
| containerlab fails (IPv6 related) | IPv6 disabled in the kernel | containerlab requires IPv6 to stay enabled |

## Summary of the record

When you are done, fill in this table. A write-up can be built from this table and the record boxes.

| Step | Result | Time stuck | One-line note |
| --- | --- | --- | --- |
| 0 Pre-checks |  |  |  |
| 1 WSL |  |  |  |
| 2 Containerlab distro |  |  |  |
| 3 Docker Desktop |  |  |  |
| 4 Memory and CPU |  |  |  |
| 5 Docker and containerlab |  |  |  |
| 6 Lab files |  |  |  |
| 7 FRR-only lab |  |  |  |
| 8 IOL image |  |  |  |
| 9 IOL + FRR |  |  |  |
| 10 Clean up |  |  |  |

Where it took longest:

&nbsp;

Where reality differed from this guide (so the guide can be fixed):

&nbsp;

## What was checked and what wasn't

| Item | Status |
| --- | --- |
| Procedures for WSL, WSL-Containerlab, containerlab, vrnetlab and FRR | Checked against the official sources on GitHub, 2026-12-31 |
| Two-node topology `iol-frr.clab.yml` | Passes `make check` and the repository tests (`tests/test_ai_command_lab.py`) |
| Installing WSL on Windows, `make up`, OSPF adjacency, ping | **Unverified** (first tried when you follow this guide) |
| Time per step, IOL boot time | **Unverified** (the times in the table are guesses) |
| Whether the dedicated distro ships git, make and python3 | **Unverified** |
| Whether OSPF stalls without matching MTU | **Unverified** (the template sets it) |

## Sources

- Microsoft: [Install WSL](https://learn.microsoft.com/en-us/windows/wsl/install) / [Advanced settings configuration in WSL (.wslconfig)](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
- containerlab: [Windows (WSL)](https://containerlab.dev/windows/) / [Installation](https://containerlab.dev/install/) / [Cisco IOL](https://containerlab.dev/manual/kinds/cisco_iol/) / [FRR](https://containerlab.dev/manual/kinds/frr/)
- [WSL-Containerlab (srl-labs/wsl-containerlab)](https://github.com/srl-labs/wsl-containerlab)
- [vrnetlab Cisco IOL notes (cisco/iol/README.md in srl-labs/vrnetlab)](https://github.com/srl-labs/vrnetlab/blob/master/cisco/iol/README.md)
- This repository: [AI command lab design memo](ai-driven-command-lab.md) / [Lab template README](../iac/ai-command-lab/README.md)
