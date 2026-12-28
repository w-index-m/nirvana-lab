# Chapter 9: For handoff while moving, every vendor helps on the premise that "it depends on the client"

![Handoff while moving: L2 and L3, and what decides the speed](images/roamv-1.svg)

*Figure: Handoff while moving: L2 and L3, and what decides the speed*

The client decides whether to change APs (Chapter 8). The network can do two things: **shorten the auth on each handoff** (802.11r, OKC, PMK caching) and **keep the IP even when the VLAN changes** (L3 roaming). The only numbers here are from Cisco documents. The other vendors did not publish handoff times.

| Item | Cisco 9800 | Meraki | Juniper Mist | HPE Aruba |
| --- | --- | --- | --- | --- |
| **802.11r** | Supported. Adaptive 11r recommended | Off by default. Adaptive 11r available (WPA2 only) | Enabled per WLAN. Off by default | Not confirmed in this handbook |
| **OKC / PMK caching** | OKC and CCKM supported. PMKID (SKC) not supported | OKC and PMK caching on by default (802.1X, etc.) | OKC pushes keys between APs via the cloud. iOS not supported | Key Management Service pushes keys to nearby APs (details not confirmed) |
| **802.11k / v** | Supported | 11v (BSS-TM) on by default from MR 29.1 | 11k and 11v (BTM only) on by default | Not confirmed in this handbook |
| **Keeping the IP across L3** | Anchor/foreign between controllers. Tunnel back to the original controller | L3 roaming with MX as concentrator. 11r cannot be used with L3 roaming | Tunnel to Mist Edge (details not confirmed in this handbook) | AOS 10: in tunnel mode the gateway keeps the IP. In bridge mode, crossing L3 means reconnecting |
| **Published handoff times** | Full auth 120ms to several seconds, OKC 8 to 100ms, 11r 4 to 50ms | Not listed | Not listed (about 20ms to scan one channel) | Not listed |

> **Watch out for**
>
> - Old clients may fail to connect to an SSID with 802.11r enabled. Test important clients first, then decide between Adaptive 11r and a separate SSID (Cisco and Meraki documents).
> - In Mist, changing the fast roaming setting restarts the AP radios, and connected clients drop once.
> - To use 802.11r on Meraki, all mixed APs must be on 26.4 or later.
> - Voice and calls such as Teams can break up if every handoff does full auth. Cisco recommends CCKM where there are many IP phones.
> - 11r and OKC keys are not shared between APs from different vendors (Chapter 12).

---

[← Previous](08-roam.md) | [Contents](README.md) | [Next →](10-vendor.md)
