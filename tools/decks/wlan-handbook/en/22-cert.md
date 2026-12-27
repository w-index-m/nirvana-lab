# Chapter 22: Certificates: there are 4 types, and any of them stops things when it expires

![Wireless LANs involve 4 types of certificates](images/cert-1.svg)

*Figure: Wireless LANs involve 4 types of certificates*

A wireless LAN using 802.1X runs on certificates. When one expires, it shows up as everyone losing connection at once. At deployment, make a list of "which certificate, where it is, and when it expires."

| Certificate | Who checks it | If it expires | Confirmed in the docs |
| --- | --- | --- | --- |
| **RADIUS server** | Clients (when connecting with PEAP or EAP-TLS) | All 802.1X users are locked out (general caution) | If clients are not set with a "trusted CA" and "server name", they may give passwords to a fake AP (general caution) |
| **Client (EAP-TLS)** | RADIUS | Only that client is locked out | Distribution needs MDM or similar. Client certs issued by Aruba Central NAC have a fixed 365-day validity. Mist and Meraki use an external PKI and can check revocation (CRL; Mist also OCSP) |
| **AP (manufacturing cert)** | Controller | The AP can no longer join | On older Cisco IOS-based APs, a signing certificate expired in December 2022, and controller upgrades were needed (FN72524) |
| **Admin UI, guest login page** | Browsers of admins and users | Warnings appear. Guest page may not open (general caution) | On-prem controllers, ClearPass, and ISE: you renew them yourself. Cloud-managed: the vendor renews them (general caution) |

---

[← Previous](21-ports.md) | [Contents](README.md) | [Next →](23-bom.md)
