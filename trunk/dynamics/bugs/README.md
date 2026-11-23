# Power-flow reactive-power cases

Each folder isolates a different mechanism. Run scripts from the repository root.

| Folder | Mechanism | Switch reduction | Reactive-limit control |
| --- | --- | --- | --- |
| [pv_q_limit_local_load](pv_q_limit_local_load/README.md) | PV-to-PQ switching must preserve local load Q | No | Enabled |
| [merged_bus_q_allocation](merged_bus_q_allocation/README.md) | Generator Q allocation must gather loads and droop injections on merged nodes | Control cases with and without switches | Disabled |
| [issue_536](issue_536/README.md) | Unconstrained generator/battery Q must not be clipped during reporting | No | Disabled |
| [continuous_shunt_q_reporting](continuous_shunt_q_reporting/README.md) | Continuous voltage-shunt output must include its solved control contribution | No | Disabled |

The merged-bus allocation case is additional coverage beyond commit
`98200aa26c`. Its disabled Q-limit control separates result allocation from
PV-to-PQ equation switching. A converged run alone is insufficient: check the
physical balance reconstructed from device powers and line-terminal flow.
