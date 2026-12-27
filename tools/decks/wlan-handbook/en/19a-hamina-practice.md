# Exercise: Try a predictive survey with Hamina

![Flow of a predictive survey in Hamina (dotted lines are paid plans)](images/hamina-1.svg)

*Figure: Flow of a predictive survey in Hamina (dotted lines are paid plans)*

Hamina is RF design software that runs in a browser. You draw walls on a floor plan and place APs, and it shows how the signal spreads as a color map (heatmap). Use it before on-site measurement to get a first idea of "how many APs are needed, and where." Even the free **Planner Lite** lets you try the whole flow on a small floor.

> Button names follow Hamina's English UI and docs as they are. The steps were checked against Hamina's official documentation on December 14, 2026.

### What the free plan can and cannot do

| Feature | Planner Lite (free) | Planner ($980/year) | Onsite ($780/year) |
| --- | --- | --- | --- |
| **Draw walls by hand, change materials** | ○ | ○ | × (no design features) |
| **Auto-draw walls with AI** | Up to 5 times | No limit | × |
| **APs you can place** | Up to 3 (1 switch) | No limit | × |
| **Automatic AP placement** | × | ○ | × |
| **Auto-draw walls from CAD/PDF** | × | ○ | × |
| **Heatmaps** | Downlink only (AP→device) | Downlink only | Uplink and downlink |
| **Reports** | Create only (no PDF export or share link) | PDF export, share link, BOM (order list) | PDF export, share link |
| **On-site measurement** | × | × (can view measurement results) | ○ (Onsite app) |

Prices are as shown on Hamina's pricing page on December 14, 2026: annual, excluding tax. Whether capacity planning (**Capacity**) is available on the free plan is not stated on the pricing page and is not confirmed.

### Steps

| Step | Action | Tips |
| --- | --- | --- |
| **1 Create a project** | Top **Project** menu → **+ New project**. Enter a name, **Country**, and **Environment** | Country decides the usable channels, so always set Japan. Environment is the building type (office, etc.) |
| **2 Import the floor plan** | Load the floor plan. To add a floor: **Floor** menu → **Add a floor** | Formats named in the docs are PDF and CAD. Whether image formats load is not confirmed in the docs |
| **3 Set the scale** | **Scale** tool on the left (key 3) or **Add scale** at bottom right. Click 2 points, enter the real length, then **Set** | Measure along a long wall or corridor. Setting it on a short span like a door gives large errors on big plans. Scales with the robot icon are auto-estimated, so always check them |
| **4 Draw walls** | **Walls** tool → **Draw** tab, pick a material, left-click to place points, right-click to finish. For AI: **Auto-draw** tab → **Auto-draw walls** | Enter wall loss as a dB value at 5GHz; 2.4GHz and 6GHz are calculated automatically. Place shelves and machines as **Attenuating Objects**, not walls |
| **5 Set the scope** | With the **In/Out of Scope Zone** tool, outline where coverage is needed. Mark elevators, stairs, storage, etc. as out of scope | Once set, the share of passing area is calculated within this scope |
| **6 Place APs** | **Access point** tool → **Add Access Point**, choose vendor, model, mounting, and height, then click on the plan. **Show more** also lets you change transmit power | Match ceiling-mount height to the ceiling height. If set above the ceiling, the AP is treated as buried in the ceiling and the signal comes out weaker |
| **7 Check channels** | Channels are assigned automatically, and 2.4GHz radios are off by default. Remove unused channels in **Channel & Network Settings** and click **Save** | If some devices need 2.4GHz ([Devices chapter](17-client.md)), right-click the AP's channel label and turn it back on per AP |
| **8 View heatmaps** | Click the legend at bottom left (**Heatmap Legend**) → **Adjust requirements** to change thresholds. Hover to see the value at that spot | Views to check: **Coverage** (strongest AP), Secondary Coverage (2nd), **SNR**, **Interference** (number of same-channel APs), **Network status** (number of unmet requirements) |
| **9 Report and BOM** | Top right **Reporting** → **Create a new report** → **Simulation**. For PDF: **Download** → **Generate PDF** | The free plan only goes as far as creating it. A BOM (list of models and mounting brackets) comes from reports in the paid Planner |

### How to set thresholds

Enter the guidelines from the handbook's [Survey chapter](19-survey.md) as they are: −67dBm for signal strength and 25dB for SNR. Hamina's automatic placement (paid) also places APs to get close to −65dBm for the 1st AP and −67dBm for the 2nd. But Hamina's docs say these are targets, not pass/fail criteria.

### Where predictions often miss

- **Wall materials:** The prediction depends almost entirely on wall loss values. Hamina's docs recommend this method for the 3 to 5 main wall types: place a 5GHz AP 3 to 5m from the wall, measure the signal on both sides of the wall, and take the difference (example: −60dBm and −68dBm give 8dB).
- **Floor plan scale:** If the scale is off by 10%, the distances between APs are also off by 10%.
- **People and furniture:** Human bodies and fixtures also weaken the signal. Check the desk results with on-site measurement after installation ([Testing chapter](29-accept.md)).

### Practice problem (works on the free plan)

![Practice floor layout (small enough for the free plan's 3 APs)](images/hamina-2.svg)

*Figure: Practice floor layout (small enough for the free plan's 3 APs)*

1. Draw the layout above by hand and make it a PDF, or use part of your own company's floor plan.
2. Set the scale using the 16m wall of the office area.
3. Draw the outer walls as concrete and the meeting room walls as gypsum board (Drywall). Mark the stairs as out of scope.
4. Place 2 APs from the vendor you plan to use in the office area, with a 2.7m ceiling.
5. Set the Coverage threshold to −67dBm and see if it is green all the way to the back of the meeting room.
6. Change the meeting room walls to concrete and see how much the colors change (to feel how much wall material matters).
7. Place a 3rd AP in the corridor in front of the meeting room, and see how Interference and Secondary Coverage change. Roaming also needs signal from a 2nd AP ([Roaming chapter](08-roam.md)).

> This practice is not from Hamina's docs. It was prepared for this handbook.

---

[← Previous](19-survey.md) | [Contents](README.md) | [Next →](20-wired.md)
