# Chapter 19: Survey and AP placement: measure the RF before and after installation

![Survey twice: "before installation" and "after installation"](images/survey-1.svg)

*Figure: Survey twice: "before installation" and "after installation"*

A survey is a health check for the radio signal. Meraki's guides recommend measuring both before and after installation. Software like Ekahau holds the radiation patterns of APs, so you can predict on paper. But wall materials and interference can only be known on site. The steps for Hamina, which you can try for free, are in the [Exercise chapter](19a-hamina-practice.md).

### Design guidelines (Meraki's guides)

| Item | Guideline | Note |
| --- | --- | --- |
| **Signal strength** | About −67dBm at the cell edge (voice-grade design) | If the design works for voice, data works with room to spare |
| **SNR** | 25dB or more | Gap above noise. The high-density guide also asks for 25dB or more across the whole area |
| **Channel width** | 20MHz on 5GHz in high density | Wider channels mean fewer non-overlapping channels |
| **DFS channels** | Use them | More 5GHz channels, so channel reuse is easier |
| **Same-channel APs** | Ideally they do not hear each other stronger than −82dBm | If they hear each other strongly, same-channel APs compete for airtime |
| **Mounting height** | Under 3m: internal antennas. 3 to 8m: downward external antennas. Wall mount: 3 to 5m above floor | High-ceiling warehouses and halls need external-antenna models ([AP types](15-types.md)) |
| **Interference check** | Include spectrum analysis in the survey | Find non-Wi-Fi signals like microwave ovens and wireless cameras |

### Points to watch in Japan

- In Japan, all 5GHz channels except W52 (ch 36 to 48) are subject to DFS. When an AP detects weather radar or similar, it moves to another channel. If you build only on DFS channels, there are fewer places to move to when this happens (general caution).
- In Japan, 6GHz is mainly for indoor low-power use ([Wi-Fi generations chapter](16-gen.md)). You cannot design for 6GHz outdoors.
- Meraki APs can broadcast a survey SSID without connecting to the cloud. But each AP must first be registered in the cloud once and added to a network.

---

[← Previous](18-req.md) | [Contents](README.md) | [Next →](19a-hamina-practice.md)
