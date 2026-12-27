# Chapter 12: Keep the management side and the APs from the same vendor, as a rule

![The management side and the APs it can manage](images/lock-1.svg)

*Figure: The management side and the APs it can manage*

A controller or cloud manages only its own vendor's APs. If Aruba manages them, the APs are Aruba. If Mist manages them, the APs are Mist. The only exception is APs that can move between two management models inside the same company.

| Management side | APs it can manage | Exception that crosses over |
| --- | --- | --- |
| **Cisco Catalyst 9800** | Cisco APs (Wi-Fi 7 needs 17.15.2 or later) | Wi-Fi 7 APs (CW917x) run on-premises or in the cloud (Meraki) with the same hardware. The license is the same Networking Subscription |
| **Cisco Meraki** | MR series and Cisco Wi-Fi 7 APs | For Wi-Fi 6E models such as Catalyst 9166, you must choose -MR (for Meraki) when you order |
| **Juniper Mist** | Mist APs (AP12 to AP66) | HPE announced Wi-Fi 7 APs that work with both Aruba Central and Mist (HPE announcement, December 2025). HPE documents call the wall-mount AP-723H "HPE's first dual-platform AP". You choose one of the two to use |
| **HPE Aruba Central / AOS** | Aruba APs | Same as above. HPE's head of networking has said the two management platforms will not be merged into one (press report) |

### What happens in the field

- **Migration means replacing APs**: If you change the management vendor, you also buy new APs (except for the in-company exceptions).
- **Do not mix on one floor**: APs from different vendors do not share fast-roaming keys, and automatic radio tuning treats the others as "foreign APs". If you must mix, it is safer to split by building or floor (general approach).
- **Monitoring other vendors' APs**: This handbook has not confirmed whether you can monitor other vendors' APs in your own dashboard.

---

[← Previous](11-cisco.md) | [Contents](README.md) | [Next →](13-impl.md)
