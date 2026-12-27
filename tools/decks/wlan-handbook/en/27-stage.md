# Chapter 27: Staging and zero-touch: make it "just plug in" on site

![Staging: finish registration and settings before going on site](images/stage-1.svg)

*Figure: Staging: finish registration and settings before going on site*

Staging is the work of registering APs and aligning settings and firmware versions before you go on site. Cloud types support zero-touch: "register them in advance, and when you plug them in on site, the settings come down."

| Method | How to register | Until the AP gets its settings |
| --- | --- | --- |
| **Cisco Catalyst 9800** | Accept on the controller side. Decide AP names and membership (tags) in advance | Finds the controller with DHCP 43 or DNS and joins. If the version differs, downloads firmware and reboots ([AP join](03-join.md)) |
| **Cisco Meraki** | Register in the Dashboard organization by order number or serial, then add to a network (general practice) | When plugged in, connects out to the cloud and gets settings and firmware |
| **Juniper Mist** | Bulk register with the claim code on the AP label or the activation code from the order. Can also register with the Mist AI app | Uses DHCP on the untagged VLAN, then DNS, then HTTPS to reach the cloud and get settings |
| **HPE Aruba AOS 10** | Register devices in HPE GreenLake and assign them to Central (general practice) | When plugged in, connects to Activate / Central over TCP 443 and gets settings |

> With any method, running a few units on a desk in advance to check versions and settings reduces rework on site (general practice).

---

[← Previous](26-order.md) | [Contents](README.md) | [Next →](28-cutover.md)
