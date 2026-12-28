# Chapter 1: Put it in wired terms, and you already know half of it

Wireless LAN parts map to wired parts almost one to one. The only difference: "air is a shared medium, and you cannot see it."

| Wireless term | Wired equivalent | In short |
| --- | --- | --- |
| AP (access point) | Access switch port | Connects by radio instead of a port. The AP itself connects to the access switch with PoE |
| SSID | VLAN (its entry point) | Each SSID is set to drop into a VLAN. SSID is not a VLAN; you "map an SSID to a VLAN" |
| WLC (controller) | A manager for many switches + an aggregation router | Puts AP config, RF tuning, and the auth gateway in one place |
| CAPWAP | A tunnel (like GRE) | Path between AP and WLC for control (UDP 5246) and data (UDP 5247) |
| APs on the same channel | A half-duplex segment on a hub | APs that hear each other on the same channel share one collision domain |
| RRM (auto RF tuning) | Routing that computes paths from neighbor info (analogy) | Resets channel and power automatically, based on how strongly APs hear each other |
| 802.1X / RADIUS | Same as wired 802.1X | The same RADIUS, such as ISE or ClearPass, works for wireless too |
| Roaming | A MAC address moving to another port | The client, not the network, decides whether to move |
| RSSI, SNR, retries | Optical receive level, CRC errors, retransmits | Metrics for link quality. Wireless always fluctuates |

---

[← Previous](00-flow.md) | [Contents](README.md) | [Next →](02-arch.md)
