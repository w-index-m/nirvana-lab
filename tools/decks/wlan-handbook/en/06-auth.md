# Chapter 6: For authentication, use 802.1X for corporate and encrypted open for guests

| Method | How it works | Where to use it |
| --- | --- | --- |
| WPA3-Personal (SAE) | Shared password. Key exchange resists brute force | Small sites, IoT |
| WPA3-Enterprise | Per-user RADIUS auth with 802.1X. Also has a 192-bit mode | Employee SSID |
| Transition mode | WPA2 and WPA3 mixed on one SSID | Only while old clients remain |
| OWE (Enhanced Open) | Encrypts traffic with no password | Guests, with a captive portal |

WPA3 requires Protected Management Frames (PMF). Cisco's WPA3-Enterprise 192-bit mode cannot be used on some APs or with FlexConnect.

---

[← Previous](05-rf.md) | [Contents](README.md) | [Next →](07-cauth.md)
