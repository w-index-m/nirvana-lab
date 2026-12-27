# Chapter 4: Where the SSID drops into a VLAN is the core of the design

### Local switching

Traffic goes from the AP straight to the switch. Make the AP's switch port a trunk that carries the client VLANs. If the DHCP server is in another VLAN, set an IP helper on the SVI. ACLs are pushed to the AP.

### Central switching

Traffic is carried over CAPWAP to the WLC and exits onto the wire at the WLC. The VLANs must exist on the WLC side, and ACLs also sit on the WLC. The AP's switch port only needs the AP management VLAN.

### Catalyst 9800 is built from "3 tags"

| Tag | Contents | Wired equivalent |
| --- | --- | --- |
| Policy Tag | Mapping of SSID (WLAN Profile) to Policy Profile (VLAN, ACL) | Assigning a VLAN to a port |
| Site Tag | Local mode or FlexConnect; Flex Profile (VLANs and native VLAN the AP must know) | A per-site template |
| RF Tag | 2.4/5/6GHz RF settings (RF Profile) | Physical layer settings |

### How Aruba AOS 10 and Mist think about it

Aruba AOS 10 has 3 modes: **bridge**, which drops traffic at the AP; **tunnel**, which carries it to the gateway in GRE (inside IPsec); and **mixed**, which splits by VLAN. For a bridge-only design, HPE's validated limit is 500 APs and 5,000 clients per VLAN domain. Crossing an L3 boundary causes a "hard roam", where the IP changes. Mist also usually drops traffic at the AP and tunnels to Mist Edge only the SSIDs that need aggregation.

---

[← Previous](03-join.md) | [Contents](README.md) | [Next →](05-rf.md)
