# Chapter 18: Requirements: decide "how many people, on what, doing what" first

![Getting the AP count from the requirements](images/req-1.svg)

*Figure: Getting the AP count from the requirements*

The number of APs depends not on floor size but on "how many devices use it at the same time, and how much." Meraki's high-density design guide recommends calculating two counts: one from bandwidth and one from the number of devices (about 25 devices per radio, about 50 devices per AP). Then take the larger one. In the guide's example, bandwidth gives 18 APs and device count gives 17, so 18 is chosen.

### What to ask as requirements

| Item | What to ask | Why it matters |
| --- | --- | --- |
| **Users** | Headcount, share using it at the same time, crowded places like meeting rooms or halls | Crowded places set the AP count |
| **Devices** | Number and generation of PCs, phones, IoT; company-issued or personal | Whether 6GHz or Wi-Fi 7 can be used depends on devices ([Devices chapter](17-client.md)) |
| **Apps** | Voice calls, meetings like Teams, business apps, video | Voice makes the RF design stricter ([Survey chapter](19-survey.md)) |
| **Areas** | Floor plans, ceiling height, wall materials, outdoors, warehouses or factories | Outdoor or dusty places need different models ([AP types](15-types.md)) |
| **Authentication** | Employees, guests, IoT, and how each one connects | Decides if RADIUS is needed and where it goes ([RADIUS chapter](07-cauth.md); if you use your company's AD, the [AD integration chapter](07a-ad.md)) |
| **Management** | Is cloud access allowed, or is it a closed network | Decides cloud-managed or on-premises ([Management models](02-arch.md)) |
| **Operations** | Who monitors, night and branch support, support period | Decides the license tier and support contract |

> Bandwidth per device varies widely by app and device, so this handbook does not fix a number. Use values measured from real usage, or the app vendor's recommended values.

---

[← Previous](17-client.md) | [Contents](README.md) | [Next →](19-survey.md)
