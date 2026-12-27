# Chapter 24: Licenses are "per AP × term". What happens when they expire differs by vendor

![What happens when a license expires](images/lic-1.svg)

*Figure: What happens when a license expires*

With every vendor, you buy the AP hardware outright and rent the management features for a term. Only Meraki's co-termination model **stops client traffic itself** once the license expires and the grace period ends. With the others, you only lose the management screens, or the display changes.

### What each tier gives you

| Product | Tiers | What the higher tier adds | Term |
| --- | --- | --- | --- |
| **Cisco (9800 / Meraki)** | Essentials / Advantage | Advantage: AI-RRM, automatic AP location, Adaptive Policy (Meraki), and more | Wi-Fi 7: 36 months or more. DNA for 6/6E: 3, 5 or 7 years |
| **Juniper Mist** | SUB-MAN (required) + add-ons | SUB-VNA: Marvis (AI assistant). SUB-AST, SUB-ENG: location. SUB-1S/2S/3S, SUB-AI are bundles | 1, 3 or 5 years |
| **HPE Aruba Central** | Foundation / Advanced | Advanced: AI features and more. Copilot needs 90% or more of the devices in the account on Advanced | 1, 3, 5, 7 or 10 years |

### How licenses are tied and where you manage them

| Product | How licenses are tied | Where you manage them |
| --- | --- | --- |
| **Cisco 9800** | One license used per AP when it joins. APs on the same controller must be on the same tier. 90-day evaluation, once only | CSSM (Smart Licensing Using Policy, 17.3.2 or later). Wi-Fi 7: CSSM for on-prem, Meraki Dashboard for cloud |
| **Meraki** | Co-term: one end date for the whole organization (device counts are pooled). Subscription: per term. You cannot mix the two models in one organization | Meraki Dashboard |
| **Juniper Mist** | Per organization. You need as many as the APs at your sites | Mist portal |
| **HPE Aruba Central** | Per device. AP and gateway licenses are separate and cannot be reused across types. Direct purchase: start can be delayed up to 90 days | HPE GreenLake |

> **Common ordering pitfalls**
>
> - If you buy a Cisco Wi-Fi 6E AP as -MR, it needs a Meraki license, not a 9800 one.
> - Cisco Wi-Fi 7: for new purchases you cannot pick a term under 36 months. 9800-CL without a license supports up to 50 APs.
> - Meraki: new organizations use Co-term by default. If you enter a Subscription key, the whole organization switches. Plan as if you cannot switch back.
> - Meraki Co-term: if you add an AP with a license, that AP does not get a longer term (the term is averaged across all units). If you add one without a license, you get a "license shortage".
> - Mist: without SUB-MAN, other subscriptions you add do not work. Match the number of subscriptions to the number of APs.
> - Aruba gateway licenses come in Advanced only. If you run AOS 10 APs in Instant mode, features that need a gateway (live upgrade, L2/L3 roaming, etc.) are not available.

### Meraki Co-term averages added licenses across all units

![With Co-term, added licenses are averaged across all units](images/lic-2.svg)

*Figure: With Co-term, added licenses are averaged across all units*

With Co-term, a license is not tied to a single AP. Meraki pools all the licenses in the organization and recalculates one end date for the whole organization. So if you add a new AP with a 5-year license, that AP does not get 5 years of its own.

- **Example:** an organization has 10 APs with 1 year left, and you add 1 AP with a 5-year license
- **Calculation:** (10 units × 1 year + 1 unit × 5 years) ÷ 11 units ≈ 1.4 years (about 498 days)
- **Result:** the end date for all 11 units moves out by only about 4 months (133 days)

To be exact, Meraki weights the average by the 1-year list price of each license type. If all APs are the same type, the result is the same as the division above. But if you add an expensive license, the end date moves out a lot (Meraki's example: 5 MR16 units with 238 days left, plus 2 MX80 units with 3-year licenses, gives 960 days left). Adding licenses only moves the end date later. Adding APs without licenses does not move the end date earlier. Instead, you get a "license shortage", where the device count is higher than the licenses.

There is also Per Device Licensing (PDL), where each unit has its own end date, but it is not offered to new customers.

### Co-term and Subscription use the same hardware. The model is set per organization

![Organizations and networks. Co-term and Subscription set end dates differently](images/lic-3.svg)

*Figure: Organizations and networks. Co-term and Subscription set end dates differently*

Co-term and Subscription run on the same hardware. The MR APs are the same. Only the way you buy and count licenses differs. The model is not set per device. It is set once per "organization" in Meraki Dashboard, and you cannot mix models inside one organization.

- **Organization:** the top-level box that holds licenses, the device inventory and administrators. Licenses are separate per organization and are not shared with other organizations
- **Network:** a box inside the organization, created per site. Meraki recommends "one network per site". Admin rights can be given for the whole organization or for a single network
- **One organization per company?** Usually one company has one organization. Meraki describes an organization as "one entity, such as a company or a school district". This is not a rule, though. Parties that are billed separately (for example, each customer managed by an MSP) get separate organizations

**Can you split a Co-term organization by site or department?** You can split settings and administrators by network, but not licenses. The end date and the device count stay as one for the whole organization. If you want separate end dates or costs per site, split the organization, or move to Subscription and tie contracts to each network.

| Item | Co-term | Subscription |
| --- | --- | --- |
| **End date** | One for the whole organization. Recalculated each time you add licenses | Per contract. Term is 12 to 84 months; you pick start and end. Not averaged with other contracts |
| **Newly added licenses** | Averaged across all units | A new contract keeps its own term as is |
| **How you buy** | Licenses for the number of devices. You do not pick a feature tier | You pick a feature tier (Essentials / Advantage). Part numbers do not depend on the model; licenses stay when you replace hardware |
| **On expiry** | After a 30-day grace period, the organization stops and clients cannot reach the internet | You can no longer manage it, but devices keep passing traffic (Amber Mode) |
| **Unit of separation** | Organization | Contract. One contract per network (one contract can also be shared by several networks) |

**Moving from Co-term to Subscription:** when you enter a Subscription key in an organization, the whole organization switches and cannot be switched back. To avoid overlap, Meraki recommends setting the contract start date after the Co-term end date. From 6 to 9 months before expiry, you can ask support to move earlier.

---

[← Previous](23-bom.md) | [Contents](README.md) | [Next →](25-price.md)
