# Chapter 17: Checks on the client side: any client can connect, but features depend on the client

![What the client decides: generation, encryption, MAC address](images/client-1.svg)

*Figure: What the client decides: generation, encryption, MAC address*

A standards-compliant client can connect to any vendor's AP. You do not need Cisco clients for Cisco APs. However, speed and available features are set by the "lower" of the AP and the client. Even with Wi-Fi 7 APs, a Wi-Fi 6 PC runs at Wi-Fi 6 speed.

| What to check | What happens | Source / confidence |
| --- | --- | --- |
| **6GHz and WPA3** | 6GHz requires WPA3. WPA2-only clients cannot join 6GHz, so keep them on 2.4/5GHz | Meraki 6E FAQ. Meraki added WPA3 Enterprise on 6GHz in MR 31.1 and WPA3 Personal transition mode in 32.1. Mist requires WPA3 or OWE for Wi-Fi 7 WLANs |
| **6E / 7 clients** | To use 6GHz, the client's wireless chip must be 6E or newer | Meraki 6E FAQ (states Windows 11 supports 6E) |
| **Roaming standards** | iPhone 5s and later, many iPads, and Apple silicon Macs support 802.11k/r/v. Intel Macs do not support k/r/v and use PMKID caching | Apple deployment guide |
| **Signal level that starts roaming** | iPhone starts looking for the next AP below −70dBm, Mac below −75dBm | Apple deployment guide. Antennas differ by model, so it recommends measuring overlap with real clients |
| **802.11r (FT) and old clients** | With FT enabled, some old clients that do not support it may fail to connect. Cisco Adaptive 11r lets only Apple clients use FT | Meraki 11r document, Apple deployment guide (Adaptive 11r is Cisco only) |
| **MAC address randomization** | Apple clients use a different MAC per network by default. Fixed on WPA2 or higher; changes every two weeks on open networks etc. (iOS 18 and later). MAC authentication, fixed DHCP assignments and client tracking stop working. Can be turned off with an MDM profile | Apple support article. Android and Windows have similar features, but default behavior is not confirmed in this handbook |
| **EAP-TLS certificates** | A certificate must be issued to each client, so MDM or similar is assumed | [Certificate chapter](22-cert.md) (general caution) |
| **IoT devices** | Many are 2.4GHz only and WPA2 only. Separate them with a dedicated SSID or per-device passwords (iPSK/MPSK) | General trend (see also the PSK table in the [RADIUS chapter](07-cauth.md)) |
| **Giteki (Japan radio certification)** | Wireless clients used in Japan also need Giteki. Check clients and IoT devices bought overseas | General rule of the Radio Act |

---

[← Previous](16-gen.md) | [Contents](README.md) | [Next →](18-req.md)
