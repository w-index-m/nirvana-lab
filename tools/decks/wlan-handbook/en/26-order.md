# Chapter 26: What to check before ordering

![An order has 4 parts: hardware, licenses, support and accounts](images/order-1.svg)

*Figure: An order has 4 parts: hardware, licenses, support and accounts*

The full set of part numbers is in the [sample designs chapter](23-bom.md), and how licenses work is in the [licenses chapter](24-lic.md). This chapter lists what to settle with the reseller before you order.

| What to check | Details | Confidence |
| --- | --- | --- |
| **Part numbers for Japan (Giteki)** | Cisco Wi-Fi 7 AP part numbers have no country; the country is set after install. Older models and other vendors may have per-country part numbers, so check they are for Japan | Cisco Wi-Fi 7: confirmed in docs. Others: check with reseller (not confirmed) |
| **Accounts** | Cisco: Smart Account (CSSM). Meraki: Dashboard organization. Mist: organization. Aruba: HPE GreenLake. Whose name it is under, and who the admins are | Confirmed in each vendor's docs ([sample designs](23-bom.md)) |
| **Aligning end dates** | Whether licenses for added APs align to the existing end date (Meraki Co-term, etc.) | [Licenses chapter](24-lic.md) |
| **Support** | Hardware replacement and support contact, Japanese-language support, term | Check contract details with reseller (not confirmed) |
| **Lead time** | Varies a lot by part number and timing. APs, switches and licenses may not all arrive on the same day | Not checked in this handbook (check when quoting) |
| **Switch refresh** | Wi-Fi 6E/7 APs often need mGig and 802.3bt. Whether to replace switches at the same time | [Wi-Fi generations chapter](16-gen.md) |

---

[← Previous](25-price.md) | [Contents](README.md) | [Next →](27-stage.md)
