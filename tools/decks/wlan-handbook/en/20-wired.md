# Chapter 20: Wired preparation: an AP works only when "power, VLAN, IP, and time" are all in place

![Wired-side preparation before plugging in APs](images/wired-1.svg)

*Figure: Wired-side preparation before plugging in APs*

Most causes of an AP not working are on the wired side. Typical cases: not enough power so some radios shut down, no IP address on the management VLAN, or clock drift that makes certificate checks fail.

| Item | What to prepare | Confirmed in the docs |
| --- | --- | --- |
| **PoE** | Estimate the switch's total power budget as AP max power × number of APs | AP-755 max 51W, CW9178I 47W. Mist recommends 802.3at or higher; at/bt power negotiation may need LLDP. Cisco Wi-Fi 7 APs do not support UPoE (60W) |
| **Uplink** | Prepare mGig ports and cables to match the AP's wired port speed | 10G needs Cat6/6A; Cat5e supports up to 5G ([Model differences](14-hw.md)) |
| **VLAN** | Carry the AP management VLAN and the VLAN for each SSID on a trunk | Mist APs get DHCP on the untagged VLAN and then look for the cloud |
| **DHCP** | Scopes for APs and for clients. Give the client scope spare room | Cisco can pass the controller location with option 43 (52 for IPv6) |
| **DNS** | Let APs resolve the controller or cloud names | Cisco can find the controller by resolving CISCO-CAPWAP-CONTROLLER.*domain-name* |
| **NTP** | Sync time on APs, controllers, and RADIUS | Meraki APs sync time over UDP 123. Clock drift makes certificate checks fail (general caution) |

---

[← Previous](19a-hamina-practice.md) | [Contents](README.md) | [Next →](21-ports.md)
