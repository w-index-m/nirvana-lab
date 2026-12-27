# Chapter 28: Migration and cutover: move a little at a time, and keep a way back

![Cutover: move a little at a time, and keep a way back](images/cutover-1.svg)

*Figure: Cutover: move a little at a time, and keep a way back*

How hard a migration is depends on what the clients have to do. If the SSID name, encryption method and password stay the same, clients reconnect to the new APs automatically. If the authentication setup (RADIUS or certificates) changes, you also have to push new settings to the clients (general caution).

| Situation | What to watch for | Confidence |
| --- | --- | --- |
| **Changing vendors** | Means replacing the APs. If you mix old and new on the same floor, roaming across vendors is not a fast handoff | [Vendor lock-in](12-lock.md) |
| **Aruba AOS 8 → 10** | A big change: Central becomes required and settings are rebuilt | Confirmed in Aruba docs |
| **Old Cisco controller → 9800** | Some 9800 versions drop support for old APs. Wi-Fi 7 APs need 17.15.2 or later | Confirmed in Cisco docs ([Cautions](33-care.md)) |
| **How to proceed** | Move by floor or by site. Cut over outside business hours, and name someone to check on site the next morning | General practice |
| **Rollback** | Decide how long to keep the old hardware and licenses, and the steps to roll back | General practice |

---

[← Previous](27-stage.md) | [Contents](README.md) | [Next →](29-accept.md)
