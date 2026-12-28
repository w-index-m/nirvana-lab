# Chapter 2: There are 4 management models. They differ in "where config lives" and "where traffic exits"

### Autonomous AP

You configure each AP one by one. This is for home or small use. As the AP count grows, config drift and RF tuning get out of hand.

### Controller-based

APs join a WLC, and the WLC pushes the config. There is "central switching", which carries traffic to the WLC, and "local switching" (FlexConnect at Cisco), which drops traffic onto the wire at the AP. Examples: Cisco Catalyst 9800, Aruba AOS 8.

### Cloud-managed

You configure and monitor in a cloud dashboard. APs reach the cloud over the internet. Traffic usually exits at the AP. Examples: Cisco Meraki, Juniper Mist, Aruba Central (AOS 10).

### Virtual controller

One AP in the group also acts as the controller. No dedicated appliance is needed. Examples: Aruba Instant AP (AOS 8), Cisco EWC (a controller that runs on an AP or a switch).

### Even with cloud, put a box on-prem when you "want to aggregate traffic"

Even with cloud management, some requirements call for an aggregation device. Examples: you want guest traffic in one place, or you want clients to roam across buildings without changing IP. Juniper Mist uses Mist Edge for this, and Aruba AOS 10 uses a gateway. Config and monitoring stay in the cloud.

---

[← Previous](01-map.md) | [Contents](README.md) | [Next →](03-join.md)
