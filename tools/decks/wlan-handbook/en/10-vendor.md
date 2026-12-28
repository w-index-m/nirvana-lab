# Chapter 10: Cisco, Juniper and Aruba differ less in the wireless itself and more in "where management lives" and "licensing"

### What is the same

- The 802.11 standards (Wi-Fi 6/6E/7)
- WPA3, 802.1X, RADIUS
- 802.11k/r, and the idea of mapping SSIDs to VLANs
- APs connect to access switches with PoE
- Automatic radio tuning

### What is different

- Whether management is on-premises, cloud, or a choice of both
- Where traffic is dropped onto the wired network
- How configuration is built (Cisco uses tags and profiles, Mist uses templates and sites, Aruba uses groups)
- License unit, term, and what happens when it expires
- How deeply AI-based operations support is built in

### Comparison of management location and licensing

| Product | Management location | License | When it expires |
| --- | --- | --- | --- |
| **Cisco Catalyst 9800** 9800-80/-40/-L, CW9800H1/H2/M, 9800-CL (virtual), EWC | On-premises. 9800-CL can also run in a public cloud | Per AP. Wi-Fi 6/6E APs use DNA Wireless Essentials/Advantage for 3, 5 or 7 years. Wi-Fi 7 APs use Cisco Networking Subscription (Wireless Essentials/Advantage, new orders 36 months minimum), managed in CSSM | Each AP shows as "expired, out of compliance". Official documents do not state whether APs stop |
| **Cisco Meraki** MR series, CW917x (Meraki mode) | Cloud (Meraki Dashboard) | Subscription for the number of APs. Wi-Fi 7 APs use Wireless Essentials/Advantage in one SKU family (LIC-CW), managed in Dashboard | Co-term model: after a 30-day grace period, client traffic stops. Subscription model: traffic continues (Amber Mode). See Chapter 24 |
| **Juniper Mist** (HPE) AP45, AP47, etc. | Cloud (Mist). Mist Edge on-premises if you need to aggregate traffic | SUB-MAN (Wireless Assurance, required), plus add-ons such as Marvis. 1, 3 or 5 years. Per organization, enough for the APs at each site | APs keep running, but you can no longer monitor or configure them in the portal. Notices start 90 days before |
| **HPE Aruba AOS 8** Mobility Conductor + controllers, Instant AP | On-premises (controller, or a virtual controller on the AP) | The 9240 gateway has perpetual licenses (Silver/Gold) that add AP capacity. This handbook has not confirmed the full picture of AOS 8 AP licensing | Not confirmed |
| **HPE Aruba AOS 10** AP-635, 730 series, 9240 gateway, etc. | Cloud (Central) is required. Register in HPE GreenLake. Gateway on-premises if you need tunnels | Per-device subscription, Foundation/Advanced. 1, 3, 5, 7 or 10 years. AP and gateway licenses are separate | After expiry, the device is detached from Central and cannot be managed. Official documents do not state whether traffic continues |

### Each vendor in one line

- **Cisco**: Has both on-premises Catalyst 9800 and cloud Meraki. A Wi-Fi 7 AP can later be switched to either management model, using the same hardware. Higher licenses add AI-RRM and automatic AP location.
- **Juniper Mist**: Built for the cloud from the start, with no on-premises controller. Its selling point is automatic analysis of "why the user experience is poor" with SLE and Marvis.
- **HPE Aruba Networking**: The older AOS 8 is on-premises (controller, or controller-less Instant). The newer AOS 10 is cloud-managed and requires Central. Moving from AOS 8 to 10 is described as a big change that means rebuilding the configuration in Central. AI features such as Copilot require 90% or more of the devices in the account to be on Advanced.

> **HPE and Juniper**: HPE completed its acquisition of Juniper Networks on July 2, 2025. Rami Rahim, the former CEO of Juniper, leads HPE's networking business. HPE's website lists names such as HPE Aruba Networking, HPE Juniper Networking, HPE Mist and HPE Marvis. HPE's announcements do not say how Aruba and Mist will be organized in the future.

---

[← Previous](09-roamv.md) | [Contents](README.md) | [Next →](11-cisco.md)
