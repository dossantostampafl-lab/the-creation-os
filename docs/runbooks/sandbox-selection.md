# Sandbox selection

Only Kata Containers or Firecracker may run privileged work (FD-020). The Rust gateway chooses the backend
(`security_gateway/src/sandbox/probe.rs`); with none available, privileged execution is denied with
`SandboxUnavailable`. Plain Docker is never a candidate. `deploy/stf/verify-host.sh` checks the host: KVM access,
`kata-runtime`, and `firecracker` plus `jailer`.

The gateway takes its backend from `STF_SANDBOX_BACKEND` (`auto`, `kata`, `firecracker`) and the availability flags
`STF_KATA_AVAILABLE` / `STF_FIRECRACKER_AVAILABLE`. On Windows/Docker Desktop, expect privileged execution to stay off;
the control plane, policy plane and Range simulation still run.
