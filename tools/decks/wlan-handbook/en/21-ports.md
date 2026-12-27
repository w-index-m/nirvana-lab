# Chapter 21: AP to controller/cloud communication: not common, each vendor has its own

![AP-to-manager communication works differently for each vendor](images/ports-1.svg)

*Figure: AP-to-manager communication works differently for each vendor*

Communication between the AP and the management side differs by vendor. Cisco's CAPWAP is a standard (RFC 5415), but each vendor extends it, so other vendors' APs never join ([Vendor lock-in](12-lock.md)). Cloud-managed APs connect outbound over HTTPS or similar, so they work once outbound traffic from inside the company is allowed.

### Ports to open (confirmed in each vendor's docs)

| Model | How the AP finds its manager | Control | Client traffic | Other |
| --- | --- | --- | --- | --- |
| **Cisco Catalyst 9800** | DHCP option 43/52, DNS, broadcast on the same segment, static setting. Priming config from 17.9.2 | CAPWAP UDP 5246 (DTLS encrypted) | CAPWAP UDP 5247 (encryption optional). With Flex, switched locally at the site | For Wi-Fi 7 APs, you decide whether Meraki or 9800 manages them |
| **Cisco Meraki** | Connects outbound to the cloud | UDP 7351 (main). HTTP/HTTPS as backup | Switched locally at the site. Tunnel to MX also possible | DNS 53, NTP UDP 123. Latest list as CSV from Dashboard Help > Firewall info |
| **Juniper Mist** | DHCP on untagged VLAN, DNS to resolve the cloud name | TCP 443 to ep-terminator and redirect.mist.com | Switched locally at the site. Tunnel to Mist Edge also possible | Destinations depend on the region where the org was created (Japan region not confirmed) |
| **Aruba AOS 10** | Connects outbound to the cloud (Activate / Central) | TCP 443 (always-on connection to Central) | When tunneled: GRE (IP 47) and UDP 4500 to the gateway | Firmware download over TCP 80/443. NTP UDP 123 |
| **Aruba AOS 8** | DNS, etc. | PAPI UDP 8211 | GRE (IP 47). UDP 4500 with CPsec | First image: TFTP 69, FTP 21, syslog 514 |

> When there is a FW in between, set its session timeout longer than the AP keepalive so UDP tunnels are not cut midway (general caution). Mist's official port list page could not be read by this handbook's fetch tool, so this was confirmed from its deployment guide.

---

[← Previous](20-wired.md) | [Contents](README.md) | [Next →](22-cert.md)
