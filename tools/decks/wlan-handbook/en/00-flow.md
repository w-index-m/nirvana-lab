# Introduction: Deployment goes "decide → prepare → order → cut over → verify"

![Deployment flow: 8 stages](images/flow-1.svg)

*Figure: Deployment flow: 8 stages*

A wireless LAN deployment follows almost the same flow as a wired switch refresh. The difference is a "measure the RF" step at the start and at the end. First you measure to decide the number and location of APs. At the end you measure to check that the result matches the design.

| Stage | What to decide | Documents to keep | Chapters |
| --- | --- | --- | --- |
| **1 Requirements** | Number of users and clients, apps used, areas, auth type, management model | Requirements list | [Requirements](18-req.md)・[Clients](17-client.md) |
| **2 Survey** | AP count, locations, channels, power | Survey report, AP placement map | [Survey](19-survey.md) |
| **3 Wired** | PoE, uplink speed, VLAN, DHCP, DNS, NTP | Switch config, IP plan | [Wired](20-wired.md) |
| **4 FW and auth** | Ports to open, where RADIUS lives, certificates | FW rule table, auth design | [Ports](21-ports.md)・[RADIUS](07-cauth.md)・[AD integration](07a-ad.md)・[Certificates](22-cert.md) |
| **5 Order** | Part numbers, license tier and term, support, accounts | Order list (BOM) | [Sample designs](23-bom.md)・[Licenses](24-lic.md)・[Ordering](26-order.md) |
| **6 Staging** | AP registration, names, versions, how to push config | AP list (name, serial, location) | [Staging](27-stage.md) |
| **7 Cutover** | Migration order, when to stop the old setup, rollback | Cutover procedure | [Cutover](28-cutover.md) |
| **8 Test and handover** | Pass criteria, ops owners and procedures | Test results, ops documents | [Testing](29-accept.md)・[Handover](30-handover.md) |

> This flow is general practice, not a procedure from a specific vendor. Vendor-specific check items are in the [checklist in the appendix](appendix-checklist.md).

---

[Contents](README.md) | [Next →](01-map.md)
