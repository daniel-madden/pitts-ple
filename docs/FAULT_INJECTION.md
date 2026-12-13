# Fault injection
Run test_resilience for concurrent sessions, a cancelled stalled response, interrupted job recovery, unavailable files, invalid endpoint bodies, operation exhaustion and corrupt result fields. A blocked operation must leave unrelated files unchanged. A cancellation must finish the session without accepting later writes. Invalid results must not become observations. Run test_simulation for permanent authentication errors, regression restoration and targeted repair. All faults are synthetic and local.

Unverified cases include physical disk exhaustion, forced shutdown during live grading/export and recovery of arbitrary linked deliverables. Never induce these failures against production storage.
