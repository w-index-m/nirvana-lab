# Appendix A: Deployment checklist by vendor

![Key points by vendor (see the table for details)](images/check-1.svg)

*Figure: Key points by vendor (see the table for details)*

This rearranges the content of each chapter by vendor, in deployment order. For items marked "not confirmed", check with your reseller or the vendor's documents.

| Item | Cisco Catalyst 9800 | Cisco Meraki | Juniper Mist | HPE Aruba AOS 10 |
| --- | --- | --- | --- | --- |
| **Account** | Smart Account (CSSM) | Dashboard organization | Mist organization (choose a region) | HPE GreenLake and Central |
| **Management device** | 9800 (appliance or virtual) | None (cloud) | None (Mist Edge if tunneling) | Gateway if tunneling |
| **AP license** | Essentials / Advantage ([Licensing](24-lic.md)) | Co-term or Subscription | SUB-MAN per AP (required). Marvis is SUB-VNA | Central Foundation / Advanced |
| **How the AP finds its manager** | DHCP 43, DNS, static | Outbound to the cloud | DHCP, DNS, outbound to the cloud | Outbound to the cloud |
| **Open on the firewall** | UDP 5246/5247 | UDP 7351, HTTPS, DNS, NTP | TCP 443 | TCP 443. GRE and UDP 4500 to the GW |
| **802.1X decision maker** | ISE or another RADIUS | Access Manager or external RADIUS | Access Assurance or external RADIUS | Central NAC or ClearPass |
| **Country setting** | Wi-Fi 7 APs: set the country after installation | Not confirmed | Not confirmed | Not confirmed |
| **Version requirements** | Wi-Fi 7 APs need 17.15.2 or later | WPA3 transition mode on 6GHz needs MR 31.1 / 32.1 or later | WPA3 MPSK needs 0.14 or later | GW 10.7.2 or later to handle other vendors' devices with NAC |
| **If the cloud connection is lost** | On-premises, so no impact | Connected clients continue. No config changes | With Site Survivability, EAP-TLS and MAB continue | Current radio plan stays. Authentication behavior not confirmed |

---

[← Previous](33-care.md) | [Contents](README.md) | [Next →](appendix-manuals.md)
