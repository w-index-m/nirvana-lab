# Wireless LAN Deployment Handbook

This handbook covers enterprise wireless LAN from Cisco (Catalyst 9800 / Meraki), Juniper Mist, and HPE Aruba. It follows the order of a deployment, from requirements to handover. It is written for network engineers who are not wireless specialists. Each chapter goes in this order: figure, explanation, table.

- The content was checked against each vendor's official documents and other sources as of December 14, 2026.
- Points we could not confirm in the documents are marked "not confirmed". General ideas that do not come from the documents are marked "general caution" or "general practice".
- Prices are the listed prices on US and UK online stores, seen on December 14, 2026. They are not the same as quotes in Japan.
- Figures are SVG files in `images/`.

## There are 4 management models (quick reference)

The management model is decided mostly by two questions: "Where is the AP configuration kept?" and "Where does client traffic leave onto the wired network?"

| Model | Where config lives | Where traffic exits | Best for | Examples |
|---|---|---|---|---|
| Autonomous AP | Each AP | AP (straight to the switch) | A few APs; homes, small shops | - |
| Controller (central) | WLC (on-prem) | WLC. CAPWAP carries both control and data | HQ or campus. When you want ACLs in one place | Catalyst 9800, Aruba AOS 8 |
| Controller (Flex) | WLC (on-prem) | AP. The tunnel carries control only | Sites across the WAN. No need to carry traffic to the WLC | Cisco FlexConnect |
| Cloud-managed | Cloud dashboard | AP (Mist Edge or Aruba gateway when you want to aggregate) | Many sites; no controller wanted on site | Meraki, Juniper Mist, Aruba Central |

## Contents

### Getting started

- [Introduction: Deployment flow](00-flow.md)

### Part 1: How it works

- [1. Mapping to wired](01-map.md)
- [2. Management models](02-arch.md)
- [3. AP join](03-join.md)
- [4. SSID and VLAN](04-vlan.md)
- [5. RF management](05-rf.md)
- [6. Authentication](06-auth.md)
- [7. Cloud management and RADIUS](07-cauth.md)
- [7-2. AD integration: design and implementation](07a-ad.md)
- [8. Roaming](08-roam.md)
- [9. Roaming by vendor](09-roamv.md)

### Part 2: Choosing products and clients

- [10. Differences among the 3 vendors](10-vendor.md)
- [11. Catalyst Center and Meraki](11-cisco.md)
- [12. Vendor lock-in](12-lock.md)
- [13. How features are built differently](13-impl.md)
- [14. Hardware differences by model](14-hw.md)
- [15. AP types](15-types.md)
- [16. Wi-Fi 6/6E/7](16-gen.md)
- [17. Client-side checks](17-client.md)

### Part 3: Running the deployment

- [18. Requirements](18-req.md)
- [19. Survey and placement](19-survey.md)
- [Exercise: Desktop survey with Hamina](19a-hamina-practice.md)
- [20. Wired preparation](20-wired.md)
- [21. Traffic and ports](21-ports.md)
- [22. Certificates](22-cert.md)
- [23. Sample designs and part numbers](23-bom.md)
- [24. Licenses](24-lic.md)
- [25. Rough costs](25-price.md)
- [26. Before you order](26-order.md)
- [27. Staging](27-stage.md)
- [28. Migration and cutover](28-cutover.md)
- [29. Acceptance testing](29-accept.md)
- [30. Handover](30-handover.md)

### Part 4: Operations and cautions

- [31. Monitoring and troubleshooting](31-mon.md)
- [32. Daily operations](32-ops.md)
- [33. Things to watch out for](33-care.md)

### Appendices

- [A. Checklist by vendor](appendix-checklist.md)
- [B. Official manuals by vendor](appendix-manuals.md)
- [Sources](sources.md)
