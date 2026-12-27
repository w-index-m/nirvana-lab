# Chapter 23: Configuration examples: see everything to order in pictures

Every model needs **AP hardware**, **per-AP licenses**, and **PoE switches**. The differences are whether a controller or gateway is needed, and where licenses are managed. Dotted boxes are items you buy only when needed.

![Catalyst 9800 (on-prem) configuration and required part numbers](images/bom-1.svg)

*Figure: Catalyst 9800 (on-prem) configuration and required part numbers*

![Meraki (cloud) configuration and required part numbers](images/bom-2.svg)

*Figure: Meraki (cloud) configuration and required part numbers*

![Juniper Mist (cloud) configuration and required part numbers](images/bom-3.svg)

*Figure: Juniper Mist (cloud) configuration and required part numbers*

![Aruba AOS 8 (on-prem) configuration](images/bom-4.svg)

*Figure: Aruba AOS 8 (on-prem) configuration*

![Aruba AOS 10 (Central) configuration and required part numbers](images/bom-5.svg)

*Figure: Aruba AOS 10 (Central) configuration and required part numbers*

### Order sheet (part number guide)

| Model | Hardware | Licenses | Support | Required accounts |
| --- | --- | --- | --- | --- |
| **Catalyst 9800** | Controller (CW9800L/M/H1/H2, C9800-L-C-K9, C9800-CL), power supply and cord, APs | Per AP. Wi-Fi 7: Networking Subscription (LIC-CW-E/A, 36 months or more, hardware-only option exists). 6/6E: AIR-DNA-E/A-3Y/5Y/7Y | Networking Subscription includes product support. Controller hardware support contract (Smart Net, etc.) not confirmed in this handbook | Smart Account (CSSM) |
| **Meraki** | APs (-MR part numbers or Wi-Fi 7), MX if needed | One per AP. Essentials includes 24-hour support and central management | Included in the license | Meraki Dashboard organization |
| **Mist** | APs, Mist Edge if needed | SUB-MAN required + add-on subscriptions. 1/3/5 years | Whether the subscription includes support is not confirmed | Mist organization |
| **Aruba AOS 8** | Controller (or Instant), APs | Silver/Gold perpetual licenses for 9240. Others not confirmed | Not confirmed | Not confirmed |
| **Aruba AOS 10** | APs, gateway if needed | AP: Foundation/Advanced. Gateway: Advanced only | Subscription includes 24-hour priority TAC. Hardware replacement (Foundational Care) sold separately | HPE GreenLake and Central |

> **Note on part numbers (Cisco)**: A trailing `-x` is the region code, `-MR` is for Meraki, and `=` is a spare. For Wi-Fi 6E 9166/9164/9162, order either -x or -MR; choosing -MR requires a Meraki license. Wi-Fi 7 APs use a single global part number with no region code, and the country is set after installation (Chapter 33).

---

[← Previous](22-cert.md) | [Contents](README.md) | [Next →](24-lic.md)
