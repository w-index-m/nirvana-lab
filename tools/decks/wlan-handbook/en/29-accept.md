# Chapter 29: Acceptance testing: check against the design with real clients

![Acceptance testing: check 6 things with real clients](images/accept-1.svg)

*Figure: Acceptance testing: check 6 things with real clients*

Testing is the work of checking "do we get the values we designed for". Meraki's high-density guide recommends checking with real clients after install. Apple's docs also recommend measuring cell overlap with the target devices, because antennas differ by model.

| Test | How | Pass criteria (guide) |
| --- | --- | --- |
| **RF** | Post-install survey. Also look for interference sources | Design values (e.g. −67dBm at cell edge, SNR 25dB or more) |
| **Roaming** | Walk between APs with a call or meeting connected | Voice and video do not drop (check by feel and in the management screen logs) |
| **Speed** | Measure at typical spots with iPerf or similar (general practice) | Values set in the requirements |
| **Authentication and VLAN** | Connect per SSID and per user type, and check which VLAN you land in. Also the guest portal | VLANs and restrictions as designed |
| **Failure** | Test controller failover, loss of the cloud link, and switch power loss | Behaves as expected (e.g. on Meraki, connected clients keep working. See [Cautions](33-care.md)) |
| **Records** | Keep the results, plus the settings and versions at that time | Include in the handover documents |

> The pass criteria are the values set in the requirements. The numbers here are design guides, not contract criteria.

---

[← Previous](28-cutover.md) | [Contents](README.md) | [Next →](30-handover.md)
