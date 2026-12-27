# Chapter 31: Monitoring looks at 3 things: RF, congestion and client logs

| What to watch | What it tells you | Wired equivalent |
| --- | --- | --- |
| RSSI | Signal strength between client and AP | Optical receive level |
| SNR | Gap between signal and noise. Cisco coverage hole detection raises AP power based on this | Link quality |
| Channel utilization | How busy the air is. Meraki advises considering another channel above 75% | Link utilization |
| Retries | Sign of interference or weak signal | CRC errors and retransmissions |
| Client count | Imbalance per AP or per radio | Clients per port |
| Event log | Time of connect, disconnect and auth failure, with the RSSI at that time | syslog and RADIUS logs |

"Good values" for RSSI and SNR change with the use case (voice, etc.) and the equipment, so it is safest to use the values in each vendor's design guide. Mist uses "SLE" to set thresholds for time to connect, coverage and throughput, and shows why they were missed. Its AI assistant, Marvis, suggests likely causes. Meraki centers on the dashboard event log, the RF spectrum view and rogue AP detection (Air Marshal).

### Order of fault isolation

1. Is it one user, the area around one AP, or everything? (narrow the scope)
2. Can they not connect (auth, DHCP), or is it slow (RF, congestion)?
3. Search the logs for auth or DHCP failures, and also check the RADIUS and DHCP servers
4. If it is an RF problem, check RSSI, SNR and channel utilization at that spot, and re-survey if needed

---

[← Previous](30-handover.md) | [Contents](README.md) | [Next →](32-ops.md)
