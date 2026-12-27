# Chapter 13: The same feature is built differently by each vendor

![The same feature, but "where and when it runs" differs by vendor](images/impl-1.svg)

*Figure: The same feature, but "where and when it runs" differs by vendor*

The wireless LAN standards are shared, but each vendor builds things differently: how configuration is grouped, automatic radio tuning, where traffic is aggregated, and where authentication happens. These differences matter during migration or when vendors are mixed.

| Feature | Cisco 9800 / Meraki | Juniper Mist | HPE Aruba |
| --- | --- | --- | --- |
| **How configuration is grouped** | 9800: profiles hang off three tags (Policy, Site, RF), and you attach tags to APs. Meraki: per network inside an organization | Inherited in order: organization templates (WLAN, RF) → site → device. Site settings override templates | AOS 10: configure in Central. AOS 8: configuration is centralized on the controller (Mobility Conductor) |
| **Automatic radio tuning** | 9800: RRM (DCA every 600 seconds, TPC, coverage hole detection). AI-RRM with higher license | The cloud decides from 30 days of history and experience metrics (capacity SLE), and applies changes nightly around 3:00. No change if SLE is 90% or higher. The AP handles radar and interference on the spot | AirMatch: Central plans every 24 hours and applies at a set time. Applied only if it improves things by 8% or more (default). In between, APs react to interference |
| **Traffic aggregation (tunnels)** | 9800: CAPWAP to the center, or FlexConnect to drop traffic at the site. Meraki: per-SSID tunnel to an MX (L3 roaming, home users) | Tunnel to Mist Edge (an on-premises appliance). Separate subscription | GRE in IPsec to a gateway (tunnel/mixed). bridge supports up to 500 APs and 5,000 clients in one VLAN domain |
| **Authentication (NAC)** | Use ISE or similar for RADIUS. Meraki can also use Meraki Cloud Authentication | Access Assurance: cloud NAC. 802.1X and MAB, integrates with Entra ID, Okta, Google Workspace. No hardware needed | ClearPass, or NAC in Central (Pro NAC counts concurrent clients) |
| **If the cloud connection is lost** | 9800 is on-premises, so not affected. Meraki: connected clients keep working, config changes are not applied. Whether new clients can join depends on settings | Not confirmed in this handbook | AirMatch periodic planning stops, but the current plan stays and reactions to radar and noise continue |
| **Location and BLE** | Automatic AP location with the 9800 higher license. CW9176 has built-in UWB and GNSS | vBLE (location without battery beacons). Asset Visibility and Engagement are separate subscriptions | Not confirmed in this handbook |

> How APIs and automation are built (NETCONF/RESTCONF on the 9800, REST APIs for Meraki, Mist and Central, and so on) was not checked for this handbook, so it is not in the table.

---

[← Previous](12-lock.md) | [Contents](README.md) | [Next →](14-hw.md)
