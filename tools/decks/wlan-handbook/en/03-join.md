# Chapter 3: The 8 steps until an AP joins the controller

This example uses Cisco APs and Catalyst 9800. It is close to how a switch joins a stack. Where the process stops tells you where the cause is.

1. **Get an IP address** (usually DHCP). Without one, CAPWAP cannot start.
2. **Find the WLC**. DHCP option 43 (52 for IPv6), DNS `CISCO-CAPWAP-CONTROLLER`, broadcast on the same segment, static setting, or the record of the WLC it joined last time.
3. **Choose the WLC**. Primary → secondary → tertiary in the set order. With no setting, the WLC with the most free capacity.
4. **Build an encrypted path with DTLS**. They exchange certificates, and all later traffic is encrypted.
5. **Request to join** (Join Request / Response).
6. **Match software**. If the version differs from the WLC, the AP downloads the image, reboots, and starts again from discovery.
7. **Receive config**. RF settings and SSIDs are pushed.
8. **Run state (RUN)**. Keepalives keep the tunnel up.

> Typical join failures (from Cisco documents): no IP address, MTU mismatch on the path, certificate expiry or compatibility issues tied to manufacturing date, and Catalyst 9800-CL not accepting more than 50 APs when it is not connected to Smart Licensing (17.7.1 and later).

With cloud management, the AP looks for the cloud instead of a WLC. Cisco Wi-Fi 7 APs (CW917x) decide whether to be managed by Meraki or by Catalyst 9800, based on DHCP, DNS, and the connection to the cloud. You can also switch later.

---

[← Previous](02-arch.md) | [Contents](README.md) | [Next →](04-vlan.md)
