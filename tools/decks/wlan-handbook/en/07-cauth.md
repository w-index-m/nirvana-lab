# Chapter 7: With cloud management, is RADIUS no longer needed?

![The controller and authentication are separate roles](images/cauth-1.svg)

*Figure: The controller and authentication are separate roles*

**The answer is "No. But you can hand the decision-maker role to the cloud."** The controller's role is to manage APs. Authentication, which decides "may this person in?", is a separate role. If you authenticate each employee with 802.1X, you need a decision-maker (a RADIUS server) somewhere. However, each vendor offers a service that takes on that role in the cloud. With it, you do not need a RADIUS server on site.

![Flow when authenticating in the cloud](images/cauth-2.svg)

*Figure: Flow when authenticating in the cloud*

### Cloud authentication by vendor

| Item | Cisco Meraki: Access Manager | Juniper Mist: Access Assurance | HPE Aruba: Central NAC |
| --- | --- | --- | --- |
| **Auth methods** | EAP-TLS (certificate), EAP-TTLS/PAP (ID and password), MAC auth, iPSK, guest login page. PEAP not listed | EAP-TLS, PEAP, TEAP, EAP-TTLS, MAC auth, multiple PSKs | EAP-TLS, MAC auth, guest login page, Wi-Fi Easy Connect, MPSK. PEAP and TTLS not listed |
| **Identity provider integration** | Entra ID (the only one named) | Google Workspace, Azure AD (now Entra ID), Okta, etc. Secure LDAP | One external IdP in the basic tier. Multiple in the paid tier (Entra ID, Google Workspace, Okta) |
| **Certificates** | Register trusted CAs. Supports external PKI and revocation checks | External PKI, revocation checks (CRL/OCSP) | Basic tier: cloud-issued certificates (fixed 365-day validity). Paid tier: your own CA too |
| **Devices it works with** | Only devices linked to the Meraki cloud by a management tunnel. No third-party devices | Mist APs and switches. Third-party devices via Mist Edge relay | Aruba devices. Third-party devices in the paid tier, via a gateway on AOS 10.7.2 or later |
| **Licensing** | Counted by concurrently connected clients. Can be ordered under each Meraki licensing model | Standard (S-CLIENT-S) or Advanced (S-CLIENT-A, with client posture check). 1, 3, or 5 years | Basic features included in the Central AP license. Paid tier counted by connected clients |
| **When the cloud is unreachable** | Cisco's data sheet says wireless can continue with "extended local auth" (exact conditions not confirmed) | With the separately sold Site Survivability (S-CLIENT-SS) and Mist Edge, Mist Edge remembers previously authenticated clients and lets them in. EAP-TLS and MAC auth only; ID-and-password methods do not work | Not in documents (not confirmed) |

> For 802.1X on Catalyst 9800 (on-prem), the basic approach is to provide a separate RADIUS server such as ISE. Access Manager is for devices connected to the Meraki cloud, so it reads as not usable with an on-prem 9800 (inferred).

### Methods without RADIUS

| Method | How it works | Good for | Watch out for |
| --- | --- | --- | --- |
| **Shared password (PSK)** | Everyone uses the same password | Small sites, visitors | When one person leaves, everyone's password must change. You cannot tell who connected |
| **Per-user passwords** | Multiple passwords on one SSID. Each password can lead to a different place (VLAN or policy) | IoT devices that cannot take certificates, dorms, hotels | Needs a process to hand out and revoke passwords. Often has limits with WPA3 or 802.11r (see below) |

- **Meraki iPSK (without RADIUS)**: Up to 5,000 per SSID (MR 30.1 and later). A group policy is applied per password. WPA3 and 802.11r cannot be used. If you add an old AP that does not meet the requirements, that SSID disappears.
- **Mist multiple PSKs**: You can set a VLAN per password. To use with WPA3, you must bind the client's MAC address to the password in advance, and only org-level settings work. Requires Access Assurance Standard or higher.
- **Aruba MPSK**: Up to 5,000 with Central NAC basic features. The paid tier allows unlimited keys and expiry settings.
- **Similar method on Cisco 9800**: Not confirmed in this handbook.

> **Rule of thumb for choosing**: For employee PCs and smartphones, EAP-TLS with certificates is the most secure, and all vendors' cloud auth supports it. With password methods (EAP-TTLS, etc.), some products cannot authenticate when the cloud is unreachable (confirmed for Mist). For IoT devices, the common approach across vendors is to separate them with MAC auth or per-user passwords. If you hand auth to the cloud, new clients may not get in when the internet is down. So make the site's line redundant, or check each vendor's "when it is down" mechanism.

The design and implementation for connecting to your company's Active Directory are covered in [Chapter 7-2](07a-ad.md).

---

[← Previous](06-auth.md) | [Contents](README.md) | [Next →](07a-ad.md)
