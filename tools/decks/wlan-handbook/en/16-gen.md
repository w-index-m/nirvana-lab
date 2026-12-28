# Chapter 16: Wi-Fi 7 is fast, but it costs more once you include switches and licenses

![What increases from Wi-Fi 6 → 6E → 7](images/gen-1.svg)

*Figure: What increases from Wi-Fi 6 → 6E → 7*

**MLO** lets a client and an AP use bands such as 5GHz and 6GHz at the same time. If one is busy, data goes over the other. **320MHz width** can be used only in the 6GHz band. Both need support on the client side.

### 6GHz and Wi-Fi 7 in Japan

- On December 22, 2023, the Ministry of Internal Affairs and Communications (MIC) allowed Wi-Fi 7 (802.11be) and 320MHz width. Japan's 6GHz band is only 480MHz wide, so two partly overlapping 320MHz channels are defined (according to an ITmedia article).
- In Japan, 6GHz use is mainly indoor and low power. Outdoor 6GHz use and extension to the 6.5GHz band are under study, and an automated frequency coordination (AFC) system is said to be needed (White Paper on Information and Communications).

### Cost differences by generation

| Item | Wi-Fi 6 / 6E | Wi-Fi 7 |
| --- | --- | --- |
| **AP listed price** | AP-635 (6E) US$986.99, Mist AP45 (6E, incl. 1-year subscription) US$1,554.99 | CW9176I US$1,454.99, CW9172I US$1,676.64, AP-735 US$1,678.95 |
| **Cisco license** | DNA Essentials/Advantage on 9800 (3, 5 or 7 years). LIC-ENT etc. on Meraki | Cisco Networking Subscription (Essentials/Advantage). Same for on-premises and cloud. New orders 36 months or more |
| **Power** | Most get full features on 802.3at (PoE+) | Full features need 802.3bt (Class 5 to 6). Works on PoE+, but drops to 2x2, USB stops, etc. |
| **Uplink** | 1G to 2.5G | 2.5G to 10G (10G needs Cat6/6A cable). Needs mGig ports on the switch |
| **Switch upgrade cost** | Existing PoE+ switches are often enough | Replacing with 802.3bt and mGig switches is expensive. This handbook did not research the amounts |

![Which generation to choose (common cases)](images/gen-2.svg)

*Figure: Which generation to choose (common cases)*

> The flowchart above is a general approach, not a vendor recommendation. Cisco Wi-Fi 7 APs support 802.3bt, but not Cisco's own UPoE (60W).

---

[← Previous](15-types.md) | [Contents](README.md) | [Next →](17-client.md)
