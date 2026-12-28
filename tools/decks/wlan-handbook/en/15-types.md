# Chapter 15: APs are easier to choose if you sort them by "where they go", "antenna" and "form"

![Main types of APs](images/types-1.svg)

*Figure: Main types of APs*

Dust and water protection is shown by the two digits of the IP rating. The first digit is dust (6 = fully protected). The second digit is water (6 = powerful water jets, 7 = temporary immersion). Outdoor models from all vendors are mostly IP66/IP67. Performance tier (2x2 or 4x4) and generation are covered in Chapters 14 and 16.

### Does each vendor have this type? (checked in datasheets)

| Type | Cisco / Meraki | Juniper Mist | HPE Aruba |
| --- | --- | --- | --- |
| **Outdoor Wi-Fi 6E** | Yes: CW9163E (IP67, -40 to 65°C, external antennas) | Yes: AP64 (IP rating not confirmed in this handbook) | Yes: 670 series AP-675/677/679 (IP66/67, -40 to 65°C) |
| **Outdoor Wi-Fi 7** | Yes: CW9177I/D/E (IP66/67, -40 to 65°C) | Yes: AP66/AP66D (IP67, -40 to 55°C) | Not confirmed |
| **Explosion-proof (hazardous locations)** | Yes: IW9167E -HZ (Class I Div 2, ATEX Zone 2, etc. Managed by 9800; not listed for Meraki) | Not found in official documents (not confirmed) | Yes: AP-675EX/677EX/679EX (Class 1 Div 2, ATEX Zone 2, IECEx) |
| **External antennas** | Yes: CW9163E, CW9177E, IW9167E | Yes: AP32E, AP47E | Yes: AP-674, AP-734, AP-754 |
| **Wall-mount** | Yes: CW9172H (Wi-Fi 7, 3 downlink ports, 1 can supply power) | Yes: AP12 (Wi-Fi 6, 4 ports, 1 can supply power) | Yes: AP-503H (Wi-Fi 6, for hotels), AP-723H (Wi-Fi 7, 2.5G uplink, 1G×2 downlink, can be managed by Central or Mist) |
| **Home and small sites** | Meraki: a normal AP tunnels to the head office MX (Teleworker VPN) | AP12 and Mist Edge (home use is listed as a use case) | AP-503HR (desktop kit, US and EU only) |
| **High density (4x4 Wi-Fi 7)** | Yes: CW9176I, CW9178I (has 4-radio mode) | Yes: AP47, AP37/AP36 | Yes: AP-755 |

---

[← Previous](14-hw.md) | [Contents](README.md) | [Next →](16-gen.md)
