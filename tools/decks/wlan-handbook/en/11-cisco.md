# Chapter 11: The choice inside Cisco: Catalyst Center or Meraki

![Cisco's two management models and where they now overlap](images/cisco-1.svg)

*Figure: Cisco's two management models and where they now overlap*

In Cisco's own words, Meraki is for customers who want "simple, in the cloud". Catalyst is the "powerful and highly customizable" model, for customers who need on-premises, want to avoid the cloud, or run isolated (closed) networks with no internet access. Catalyst Center is a management and analytics layer that sits on top of the 9800. The 9800 works without Catalyst Center.

The differences are in **where it runs** and **how far you can customize it**. The table below uses items from Cisco's wireless licensing feature matrix. Items available only in the higher tier (Advantage) are marked "Adv".

| Capability | Catalyst Center + 9800 | Meraki Dashboard |
| --- | --- | --- |
| **Where it runs** | ○ Your own appliance, or virtual (ESXi, AWS, Azure) | ○ Cisco's cloud |
| **Closed network with no internet** | ○ Cisco recommends it for closed networks | × Requires a cloud connection |
| **Detailed CLI configuration** | ○ The 9800 has both CLI and GUI | × Mostly GUI configuration (guess: less detailed customization than the 9800) |
| **Day-0 automation** | ○ Plug and Play, site design and bulk provisioning | ○ Zero-touch (unbox and plug in) |
| **Software updates** | ○ Image management (SWIM). Patch management is Adv | ○ Automatic firmware updates |
| **SD-Access (fabric)** | ○ Adv | × Not listed in the matrix |
| **Separating traffic by group** | ○ Group policy with ISE, flexible segmentation (Adv) | ○ RADIUS and policies, Adaptive Policy (Adv) |
| **Health dashboards** | ○ Health views for overall, network, client and application | ○ Experience Metrics, etc. |
| **AI analytics and root cause** | △ Adv: AI Network Analytics, issue detection with guided fixes, Machine Reasoning Engine, Client 360, etc. | △ Adv: AI configuration suggestions. Client 360 and others also appear in Cisco documents |
| **Packet capture** | △ Adv: Intelligent Capture and spectrum analysis | ○ Intelligent Capture. AI Packet Capture with Adv |
| **Automatic radio tuning** | ○ Optimized RF. AI-RRM with Adv | ○ AutoRF. AI-RRM with Adv |
| **Guest login page** | △ Adv: automated guest setup with ISE | ○ Splash page as standard |
| **Location** | ○ Cisco Spaces Essentials. Adv adds automatic AP location and Spaces Advantage | ○ Location analytics, Spaces Essentials, Scanning API. Adv adds automatic AP location |
| **API and automation** | ○ DevOps integration. Adv adds third-party integration | ○ Automation API and Scanning API |
| **Large scale, many sites** | ○ Global Manager gives one view of multiple Catalyst Centers | ○ Many sites in one dashboard (Cisco does not publish scale numbers) |

> ○ = available, △ = available in the higher tier (Advantage), × = not available or not listed in the matrix. The table is based on the Cisco Wireless Licensing Feature Matrix. Parts marked "guess" are not in Cisco's documents; they are this table's reading.

### Where they now overlap

- **Same AP**: Wi-Fi 7 APs (CW917x) can be managed by either the 9800 or Meraki (Chapter 12).
- **Same license**: Cisco Networking Subscription has the same form for on-premises and cloud. However, so far only Wi-Fi 7 APs are unified. Wi-Fi 6/6E still use separate licenses as before.
- **One view**: There is a feature to monitor Catalyst devices in the Meraki dashboard (Cloud Monitoring for Catalyst), and an AI assistant that works with both. Switches that can be managed either way, such as the C9350, are also appearing.

> **How to choose, rough guide (guess)**: If you have few network staff and many sites, choose Meraki. If you need a closed network, want fine-grained segmentation with SD-Access or ISE, or want to customize with the CLI, choose Catalyst Center and the 9800. This is the split we read from Cisco's explanations. When you decide, also consider that the available features change a lot depending on whether you buy the higher tier.

---

[← Previous](10-vendor.md) | [Contents](README.md) | [Next →](12-lock.md)
