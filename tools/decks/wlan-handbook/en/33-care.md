# Chapter 33: Cautions: law, power, software versions, certificates, expiry, cloud

![Cautions for deployment and operations](images/care-1.svg)

*Figure: Cautions for deployment and operations*

### 1. Japan's radio rules and country settings

- The 6GHz band is mainly for indoor low power. Outdoor use is still under review (Chapter 16). Vendor datasheets also state that 6GHz on outdoor APs depends on national approval.
- Cisco Wi-Fi 7 AP part numbers have no country; the country is set after install. Methods: GPS, learning from nearby APs, Meraki Dashboard, or a config file (RAF). Until the country is set, the region stays "-UN".
- Equipment used in Japan must meet Japan's technical standards (Giteki). Check the Japan handling for each part number with the reseller before ordering (this handbook does not check each part number).

### 2. Power and cabling

- Estimate the switch's total PoE budget as the AP's maximum power draw × number of APs. AP-755 draws up to 51W, CW9178I up to 47W.
- 10G uplinks need Cat6/6A. Cat5e goes up to 5G.
- Cisco Wi-Fi 7 APs do not support Cisco's own UPoE (60W).

### 3. Software versions and AP support

- Cisco TAC recommends 17.18.4a (October 2026 release) for the 9800 alone. 26.1 drops the C9117, and 26.2 drops 11ac Wave 2 APs such as the 1800/2800/3800/4800. 17.16 is a short-lived release and does not support Wi-Fi 7 APs.
- Wi-Fi 7 APs need 17.15.2 or later on the 9800.

### 4. Certificate expiry

- On old Cisco IOS-based APs, the signing certificate expired in December 2022, and APs could no longer join the controller (Field Notice FN72524). The fix is to update the controller. The more old APs you keep, the more likely you hit this kind of expiry.
- The RADIUS server certificate used for 802.1X also expires, and when it does, authentication stops for everyone (general caution).

### 5. License expiry

- See the figure in Chapter 24. Meraki Co-term in particular stops traffic after the 30-day grace period, so put expiry tracking into your operations procedures.

### 6. When the cloud is unavailable

- Meraki: connected clients keep working. Setting changes are not applied, and whether new clients can join depends on the "behavior when disconnected" setting. Wi-Fi 6 and later APs on firmware 28.1 or later reboot after 8 hours without a cloud connection.
- Aruba AirMatch: scheduled RF planning stops, but the current plan stays.
- Mist: not checked in this handbook.

### 7. Migration pitfalls

- Moving from Aruba AOS 8 to AOS 10 is a big change: Central becomes required and settings are rebuilt.
- A migration that changes vendors means replacing the APs (Chapter 12).

### 8. How to track vulnerability notices

Every vendor publishes official vulnerability notices. For example, in May 2025 a CVSS 10.0 vulnerability (CVE-2025-20188) was published for Catalyst 9800. You can check Cisco Security Advisories, HPE Aruba's public CSAF page, and Security Alerts in the Mist documentation (examples are in the sources).

---

[← Previous](32-ops.md) | [Contents](README.md) | [Next →](appendix-checklist.md)
