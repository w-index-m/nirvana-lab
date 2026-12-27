# Measuring internet latency (overview)

[日本語](internet-latency.md)

[![Video](images/internet-latency-poster-en.jpg)](videos/internet-latency-en.mp4)

▶ [Video (about 1 min 30 s)](videos/internet-latency-en.mp4). The screens are in Japanese. Setup and internals: [edge-watch.md](edge-watch.md) (Japanese)

When someone says "the site is slow", Nirvana's **EDGE** screen answers three questions.

| Question | Where to look | What you learn |
|---|---|---|
| Is it slow now? | The site's box on the EDGE screen | Which step took the time: DNS, connect, TLS, wait or receive |
| When was it slow? | 履歴(1週間), the history button | The trend over 1 hour to 1 week, and a notice when a site is at least 3 times (and 100 ms) slower than usual |
| Where is it slow? | 途中の経路, the path button | Each device on the way, measured hop by hop, with the slow section in yellow |

## Screens

### Is it slow now?
![EDGE screen](images/cyber-view-edge.jpg)

Timed with real web requests. The red site is a test server that was stopped on purpose.

### When was it slow?
![History](images/cyber-view-edge-history.jpg)

The week of data in this picture is made-up, to check the display.

### Where is it slow?
![Path](images/cyber-view-edge-hops.jpg)

A test network with a 30 ms delay each way. Dots are the devices on the way. The thick yellow line is the slow section.

## Getting started

1. In the control panel, open the つなぎ先 (Connections) tab. Under エッジ監視(CDN), enter `Main site|https://www.example.com/` and press 保存 (Save).
2. Press **AWS**, **Azure** or **Google Cloud** to add that cloud's Tokyo, Osaka, Singapore and Virginia regions.
3. Press サイトにつながるか試す to test the connection, then restart Nirvana from the 稼働状況 (Status) tab.

## Finding the cause

| What you see | Likely cause |
|---|---|
| Every target is slow at the same time | Your own line, office network or provider |
| One target is slow, with a long "wait" | The site itself |
| One target is slow, with a long "connect" | The path to it. Open the path view to find the section |
| One hop is slow but the next one is fast | Nothing. That device just replies late |
| A hop shows no reply | Not necessarily a fault. Many devices are set not to reply |

## What it cannot measure

| Item | Why |
|---|---|
| Line speed (Mbps) | Needs a different test that sends a lot of data |
| Latency from other regions | Needs measuring points there |
| Whether the outbound or return trip is slow | Only the round trip is known |
| Exact round trip on a PC behind a proxy | "Connect" then includes the trip through the proxy |

## Tested, and not yet tested (2026-12-24)

- **Tested**: real Cloudflare, Fastly, CloudFront, Azure Front Door, Google, and four regions each of AWS, Azure and Google Cloud; path measurement across four real router hops built inside one Linux machine
- **Not yet**: path measurement on Windows, a real Akamai site, a full week of continuous running, and paths across the public internet (hidden by the test environment's network limits)

Video voice: Kokoro (Apache 2.0). Script: `tools/video/features/latency_en.json`.
