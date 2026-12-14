# RightFirst: Warangal-area prototype
Send each crash victim, from the roadside, to the hospital that can give definitive care soonest.

**Research prototype. The hospital list is unverified and travel conditions are assumed. Not for real emergencies.**

## 1. Theme and problem
Theme: Emergency Care that Saves Crash Victims. The nearest hospital may not be able to treat the
injury, so the victim is referred and moved again. We found 74 hospital names or groups in Warangal,
Hanamkonda, Kazipet and the towns around them. 14 are listed with, or advertise, neurosurgery, and all 14 are in
the tri-city; the Jangaon and Narsampet area hospitals are listed without it. Victims also often arrive without
an ambulance: in a Central India hospital study only about a third came by 108.

## 2. Solution overview
- `web/rightfirst.html`: one offline page, in English, Telugu and Hindi, for a call taker, auto driver or
  bystander. Pick the place and what you see; it names the hospital and an estimated time.
- A map of where neurosurgery cannot be reached within 60 minutes.
- A planner for where ambulances wait.

Related work: Tamil Nadu's TAEI already uses graded trauma centres, referral links, advance alerts and
hotspot ambulance placement. PM RAHAT links crash victims to hospitals through 112. RightFirst adds a check
of treatment cover before the vehicle leaves, including vehicles that are not ambulances.

## 3. How it works
- Roads form a graph; Dijkstra gives travel times (`core.py`).
- Head injury needs neurosurgery; chest or belly needs general surgery and polytrauma; a fracture needs orthopaedics.
- Choose the capable hospital with the shortest time. With airway or bleeding danger, if it is more than
  20 minutes beyond the nearest place, get first aid there first.
- Standby points: greedy maximal covering of crash sites within 60 minutes.

## 4. Setup and run
Python 3.10+. To use the page, open `web/rightfirst.html` in a browser.

    pip install -r requirements.txt
    python test.py         # hand-checked cases and data checks
    python build_data.py   # writes data/
    python evaluate.py     # results in out/
    python seeds.py        # spread across 20 random draws
    python build_web.py    # rebuilds the page
    pip install playwright && playwright install chromium
    python check_page.py   # page vs Python on 500 random cases

## 5. Data, components and cost
| Input | Status |
| --- | --- |
| Area and town positions | public map coordinates; Naimnagar, Hunter Road and Mulugu Road centres are assumed (`data/areas.csv`) |
| Road lengths | straight lines, x 1.06 on highways and x 1.15 on city links; within 3 km of published distances to Jangaon, Narsampet, Wardhannapet |
| Hospitals | `data/hospitals.csv`: one row per hospital, with area, specialities, source and whether it is used |
| Khammam and Karimnagar road weights | [police counts reported by The Hans India](https://www.thehansindia.com/news/cities/warangal/cp-orders-urgent-safety-measures-at-22-accident-prone-spots-1127500) (108 and 79 crashes in 3 years) |
| Other road weights, speeds, injury mix, cover on duty, ambulance bases | ASSUMED |
| Travel mode shares | 108 share from a [Central India study](https://pmc.ncbi.nlm.nih.gov/articles/PMC13722254); auto and private vehicle shares from a Haryana study cited there; rescaled to 100%; not Warangal |
| Crashes | 4,000 synthetic points placed on the corridors |

About the hospital list:
- 25 hospitals are used. Government sources give the specialities of most of them: an undated
  [employee health scheme list](https://mcrhrdi.gov.in/fcg22020/week5/EHS%20HOSPITALS.pdf).
- Medicover, Ajara, Apollo Reach NSR, Ekashilaa, Chakravarthy and Sri Lasya rest on their own websites or listings.
  They are marked "hospital's own claim".
- Hospitals found on a [newer government recognition list](https://dme.telangana.gov.in/open_record.php?ID=196)
  or elsewhere without verified trauma services are recorded but never chosen. They may well treat some injuries.
- Also left out: an "Area Hospital" that the old list gives without a town.
- Left out: eye, dental, maternity and other single-speciality hospitals; doubtful trauma codes against
  maternity, chest and eye hospitals; the new Warangal Multi Super Speciality Hospital, not fully open yet.
- It is not a complete census. No hospital was phoned or visited, and none gives live duty status.
- A hospital is placed at the centre of its area, not at its gate, so hospitals in one area tie on time.

Components: Python (numpy, pandas, scipy, matplotlib) and one HTML file. No hardware. Rough six-month
pilot estimate: Rs 4-8 lakh (assumption, not a quotation).

## 6. Results, conditions and where it fails
Simulated head, chest and belly cases:

| | Nearest hospital | All serious to MGM | RightFirst, list only | RightFirst, live status |
| --- | --- | --- | --- | --- |
| Definitive care within 60 min (%) | 46.1 | 45.0 | 60.1 | 69.3 |
| Median minutes | 64.4 | 65.6 | 50.5 | 45.1 |
| Moved a second time (%) | 49.9 | 16.0 | 18.2 | 1.6 |

"Nearest hospital" means any of the 25 in the closest area. Minutes run from the emergency call for ambulance
cases, and from the decision to move for autos and own vehicles. "Live status" assumes hospitals report
specialist cover, which is not available today.

Within 60 min (%) when conditions change:

| Scenario | Nearest | All to MGM | List only | Live status |
| --- | --- | --- | --- | --- |
| Government list only, no hospital claims | 35.0 | 43.8 | 54.7 | 64.5 |
| Monsoon (speeds -20%) | 38.9 | 33.9 | 50.6 | 58.3 |
| Speeds +20% | 50.7 | 54.4 | 68.3 | 78.5 |
| Specialist cover -20 points | 37.7 | 36.2 | 48.1 | 66.7 |
| Half of bystanders use the page | 46.1 | 45.0 | 55.4 | 61.4 |
| Only 108 crews use it | 46.1 | 45.0 | 50.8 | 53.8 |

What this says, including against us:
- Across 20 other random draws of crashes, the list-only figure ran from 57.5% to 60.8% and the nearest
  hospital from 43.5% to 46.8%, so the 60.1% above is on the higher side of typical (average 58.7%).
- Most of the gain is for head injuries (42.1% nearest, 44.8% MGM, 58.2% list only) and chest or belly
  (55.3%, 45.3%, 64.4%).
- For fractures a list alone gives almost no gain over the nearest hospital (68.3% against 67.9%). Only live status helps much (77.5%).
- Gains shrink when fewer people use it.
- Neurosurgery within 60 minutes (ambulance, daytime) is reachable from none of the modelled Kazipet-Ghanpur,
  Ghanpur-Jangaon and Narsampet-Mulugu stretches (`out/golden_hour_gap.csv`).
- Standby planning, ambulance cases not used for planning: 63.6% to 80.1% within 60 min against assumed bases
  (response times at daytime speeds).

Not modelled or untested: Hyderabad and Karimnagar hospitals (so the Jangaon and Huzurabad ends look worse
than they are), traffic jams beyond a speed change, busy ambulances, beds, fees, CT and blood availability,
deaths on the way, triage mistakes by bystanders. No doctor has approved the triage rules, no user has tested
the page, and the Telugu and Hindi text needs a native-speaker check.
Place and hospital names on the page are in English only.

## 7. Demo and pitch links
- Demo video: [PASTE GOOGLE DRIVE LINK]
- Pitch deck: https://canva.link/ngfeb2syzxpefl2

## 8. Team
Shivam Singh, NIT Warangal (idea, analysis, proof of concept).
Prateek Prasoon , NIT Warangal
Developed with AI assistance (Claude)
