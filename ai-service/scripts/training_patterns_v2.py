"""
Sentence patterns for data/train_v2.json and data/validation_v2.json.

Written without reusing any wording from the evaluation sets. One pattern per line.
Slots, filled by generate_dataset_v2.py:
  [1] [2] ...   name of a supported metric         [1v]  its value        [1w]  an earlier value
  [list]        one or more metric names           [listv]  names with values
  [o] [p]       labs outside the 20 metrics        [ov] [pv]  their values
  [age] [side] [n] [dose] [drug] [food] [visit]    general variation
"""


def _lines(text):
    return [line.strip() for line in text.strip().splitlines() if line.strip()]


TRAIN = {
    # One metric, very short
    "short": _lines("""
        Recheck [1] tomorrow.
        [1] was [1v] today.
        Add [1] to the next draw.
        [1] low, will repeat.
        [1] high for the second week.
        Trend [1].
        Follow [1] daily.
        [1] within the normal range.
        Awaiting [1].
        [1] improved from yesterday.
        [1] unchanged at [1v].
        Please send [1] stat.
        New drop in [1].
        Latest [1]: [1v].
        [1] slightly above range.
        Abnormal [1] noted.
        [1] ordered.
        No change in [1].
        [1] sent, result to follow.
        Monitor [1] on this dose.
        [1] now [1v], was [1w] last week.
        Worsening [1].
        [1] stable on repeat.
        [1] reviewed, acceptable.
        Check [1] before the infusion.
        Critical [1] of [1v] called to the team.
        Outpatient [1] in one week.
        [1] corrected.
        Elevated [1] at intake.
        [1] redrawn from the other arm.
        Need [1] before surgery.
        [1] down to [1v].
        [1] up from [1w] to [1v].
        Borderline [1].
        Told the patient the [1] result.
        [1] result discussed by phone.
        Weekly [1], please arrange.
        Target [1] reached.
        [1] marked abnormal on the printout.
        Serial [1] every 6 h.
        Normal [1].
        [1] not yet at goal.
    """),
    # Abbreviations and numbers only
    "shorthand": _lines("""
        [1] [1v]
        [1] [1v] (L)
        [1] [1v] (H), repeat pending
        [1] [1v], [2] [2v]
        [1] [1v] / [2] [2v]
        [1] [1v] / [2] [2v] / [3] [3v]
        [1]: [1v]; [2]: [2v]
        [1]: [1v], [2]: [2v], [3]: [3v]
        Labs: [1] [1v], [2] [2v]
        Labs: [1] [1v], [2] [2v], [3] [3v], [4] [4v]
        AM labs - [1] [1v], [2] [2v], [3] [3v]
        Pre-op: [1] [1v], [2] [2v]
        06:00 [1] [1v] [2] [2v] [3] [3v]
        Day [n]: [1] [1v], [2] [2v]
        repeat [1] [1v] (prev [1w])
        [1] [1w] > [1v]
        [1] [1v] H, [2] [2v] L
        Results today [1] [1v], [2] [2v], rest pending
        [1] [1v] [2] [2v] [3] [3v] [4] [4v] [5] [5v]
        bloods: [1] [1v] & [2] [2v]
        D/C labs [1] [1v], [2] [2v], [3] [3v]
        ED: [1] [1v], [2] [2v], [3] [3v], [4] [4v]
        f/u [1], [2]
        [1]/[2]/[3] ordered
        [1] [1v] x2
        ICU 0400: [1] [1v]; [2] [2v]; [3] [3v]; [4] [4v]; [5] [5v]
    """),
    # Ordinary sentences with one or more metrics
    "sentence": _lines("""
        Dizziness on standing since starting the new tablets; [list] requested.
        We will repeat [list] at the next visit.
        [age]-year-old with three days of diarrhea. Sent [list].
        The resident reviewed [list] with the patient this afternoon.
        Pharmacy asked for [list] before releasing the next dose.
        Results are back: [listv].
        Please add [list] to the sample already in the lab.
        Weakness in both legs, so [list] will be checked tonight.
        Transferred from an outside hospital with [listv].
        Her cardiologist would like [list] every month.
        Confusion overnight prompted a repeat of [list].
        [list] remained stable through the hospital stay.
        The dialysis nurse recorded [listv] before treatment.
        Clinic letter: [listv]. No action needed.
        The latest report includes [list], and copies went to the patient.
        Palpitations at rest. [list] drawn in triage.
        Reviewed trends in [list] over the past [n] months.
        Outside records show [listv].
        Annual physical. [list] to be collected fasting.
        Surgery was postponed to allow correction of [list].
        Lab results from this morning included [listv].
        Vomiting since last night, unable to keep fluids down. Check [list].
        Nephrology recommends following [list] twice a week.
        Hold the next cycle until we have reviewed [list].
        [list] came back normal and she was reassured.
        On day [n] of admission the lab reported [listv].
        Muscle twitching noted on exam; will send [list].
        A second sample confirmed the abnormal [list].
        Discharged home with instructions to have [list] drawn on Monday.
        Telephone advice: attend for [list] this week.
        Admission bloods showed [listv].
        Weight loss and night sweats. Initial tests: [list].
        Last year his report flagged [list] as abnormal.
        [listv] on the sample taken before breakfast.
        Oncology nurse will call with [list] before the infusion.
        The night team is asked to follow up [list].
        Routine monitoring for lithium therapy: [list].
        Prenatal visit at [n]0 weeks, [list] collected.
        Fatigue for [n] weeks. Primary care ordered [list].
        Rapid response called; point-of-care testing gave [listv].
        [list] should be rechecked four hours after the infusion ends.
        The intensivist reviewed serial results for [list].
        Since the last visit, [1] has fallen from [1w] to [1v].
        Since the last visit, [1] has risen from [1w] to [1v] and [2] is now [2v].
        There was a mild abnormality of [list], not requiring treatment.
        Nursing home resident with poor intake. Family agreed to testing of [list].
        [1] was [1v] and [2] was [2v], both close to baseline.
        Although [1] was acceptable, [2] was [2v].
        The [1] result of [1v] does not fit the clinical picture, so it will be repeated.
        Reviewed his [1] result from the kidney clinic and ordered a repeat for spring.
        Only [1] was outside the reference interval.
        Pediatrics: poor feeding for two days, [list] sent.
        Travel clinic screening included [list].
        Please fax [list] to the referring office.
        [list] requested by the anesthetist for tomorrow's list.
        School nurse referral for fainting. Will obtain [list].
        Her last [1] was [1v], measured [n] weeks ago.
        Bruises on both forearms without injury; [list] requested urgently.
        Post-transplant protocol: [list] every morning.
        The home health nurse collected [list] today.
        Headache and nausea after a long hike. ED sent [list].
        Trial enrollment requires a baseline [list].
        Insurance medical: [listv].
        Swelling of both ankles. Plan: [list] and review in clinic.
        Results for [list] have stayed abnormal, so they were sent out for a second opinion.
        [list] tested today as part of the annual diabetes review.
    """),
    # Longer notes
    "long": _lines("""
        [age]-year-old woman seen in urgent care with four days of watery stools. She has been drinking tea but little else. Mucous membranes were dry and the abdomen was soft. Lab work returned [listv]. She received a liter of fluid and felt less lightheaded. Return precautions were given.
        Hospital day [n]. The patient slept well and tolerated breakfast. Lungs are clear and the incision is dry. Overnight results: [listv]. Plan is to walk three times today, remove the urinary catheter and repeat [1] in the morning.
        Mr. T came with his daughter for a medication review. He forgets his evening pills about twice a week. There were no falls. We went through each bottle and stopped two duplicates. I ordered [list] because he has not had blood work for over a year. A pill organizer was supplied.
        CHIEF COMPLAINT: weakness. HISTORY: [age]-year-old man, one week of low energy, no fever, no travel. EXAM: tired appearing, heart regular, no edema. DATA: [listv]. ASSESSMENT AND PLAN: admit for observation, telemetry, and reassessment by the day team.
        The patient was brought in from a nursing facility after two days of refusing meals. Staff noticed that she was sleepier than usual. Temperature was normal. The chest film was clear. Initial blood work showed [listv]. Her son confirmed that she would want treatment. Fluids were started and the facility was informed.
        Follow-up after hospital stay for heart failure. Breathing is easier and he can climb one flight of stairs. Weight is down [n] kilograms. We reviewed his diary and the low-salt diet. Because the water pill was increased, [list] will be checked in ten days. Next appointment is in one month.
        Postoperative visit. The wound edges are together and there is no drainage. Pain is controlled with acetaminophen. She is eating normally and has returned to light work. Before surgery her [1] had been [1v]; today it is [1w]. No further surgical follow-up is needed.
        Phone call from the visiting nurse at 14:30. The patient has been more tired and spent most of the day in a chair. No chest discomfort. Samples taken this morning gave [listv]. I spoke with the on-call physician, who asked for a clinic visit tomorrow and for the diuretic to be held tonight.
        This [age]-year-old teacher has had heavy periods for about a year. She feels short of breath on hills and craves ice. Examination showed pale conjunctivae. I have asked for [list] and referred her to gynecology. We talked about iron-rich foods and she will come back in three weeks.
        ICU progress note, day [n]. Remains intubated on minimal settings. Sedation is being lightened. Urine output has picked up. Morning chemistry and counts: [listv]. Will continue feeds at the current rate, turn every two hours, and update the family this evening.
        A [age]-year-old farmer cut his hand on wire five days ago. The skin around the wound is red and warm. He has been taking leftover antibiotics. We cleaned and dressed the wound and gave a tetanus booster. Blood was drawn for [list]. He will return in 48 hours.
        Wellness visit. She exercises four days a week and does not smoke. Family history includes diabetes in her father. Blood pressure and weight are ideal. Blood was taken for [list] and results will be posted to the portal. Next screening colonoscopy is due in five years.
        The patient has Crohn's disease and reports six loose stools a day. Appetite is poor. There is mild tenderness on the [side] side without guarding. Recent tests: [listv]. We will discuss a change of therapy at the team meeting and arrange nutrition support.
        He was found confused at a bus stop and brought in by police. There were no signs of head injury. He could give his name but not the date. Bedside and formal testing gave [listv]. After two hours of fluids he was fully oriented. Social work met with him before discharge.
        Dictated note. Thank you for referring this pleasant [age]-year-old gentleman with long-standing high blood pressure. He feels well and has no urinary symptoms. Your letter mentions [1] of [1v] and [2] of [2v]. I have repeated both and requested an ultrasound. I will write again when the results are available.
        Labor and delivery triage. [n]6 weeks, first pregnancy, headache since this morning. Reflexes are brisk and there is some swelling of the hands. Fetal tracing is reassuring. We sent [list] urgently. She was moved to a quiet room and the obstetrician is on the way.
        Emergency department course: arrived by private car with nausea and flank discomfort on the [side]. Pain improved after ketorolac. Imaging showed a small stone. Testing included [listv]. He was able to drink and was discharged with a strainer and a urology referral.
        Pre-anesthesia assessment. No previous reactions to anesthetics. Mouth opening is good. She takes one tablet for blood pressure and will skip it on the day. Reviewed [listv], all acceptable for the planned procedure. Fasting instructions were explained and a leaflet given.
        The child has had a cough and fever since Sunday and is drinking less. Parents counted three wet diapers in the last day. She was alert and smiled during the exam. Ears and throat were normal. We sent [list] and will call the family tonight. Oral rehydration was started in the clinic.
        Oncology clinic. Cycle [n] was delayed by a week because of a cold. He now feels ready to continue. No mouth sores, no numbness. Counts and chemistry from yesterday: [listv]. Dose is unchanged. He will call if he develops a temperature above 38.
        Rehabilitation unit. The patient transfers with a frame and is making steady progress on stairs. Mood is brighter. Because of recurrent leg cramps, we requested [list] yesterday, and [1] was [1v]. The team will review her exercise plan and heel raise on Thursday.
        She collapsed during a hot yoga class and was unresponsive for under a minute. No shaking was seen. On arrival she was talking and her ECG was normal. Samples showed [listv]. She rested, had soup and a sandwich, and went home with a friend.
        Endocrine follow-up, last seen in winter. Energy is better since the dose change. No tremor or heat intolerance. The neck is not enlarged. He asked whether his [1] of [1v] was a concern, and we compared it with previous years. [2] will be added to the next set of tests.
        Hospice nurse visit at home. The patient is comfortable and mostly sleeping. Breathing is quiet. The family has decided that monitoring of [list] should stop after this week, and the last sample was collected today. A volunteer will sit with him on Saturday.
        Consult question: is it safe to continue the current regimen? The patient is [age] and has taken it for eight years without side effects. We looked at [1] ([1v]), [2] ([2v]) and [3] ([3v]) from this week and at the bone scan. Recommendation: continue, and review again in twelve months.
    """),
    # Supported metrics next to labs outside the 20
    "mixed_other_lab": _lines("""
        [o] [ov] and [1] [1v].
        [1] [1v], [o] [ov].
        [1] [1v], [2] [2v], [o] [ov], [p] [pv].
        [o] was [ov]; [listv].
        Send [o], [list] and [p].
        Please order [list] together with [o].
        [o] is being followed by another team; we will repeat [list].
        Admission tests: [o] [ov], [listv], [p] [pv].
        Her [o] was reassuring, but [1] was [1v].
        Still waiting for [o]. [1] is back at [1v].
        [list] and [o] were normal at the last check.
        The panel covered [o], [p], [list].
        [o] rose to [ov] while [1] stayed at [1v].
        Rash and joint pains for a month. Tests: [o], [p], [1].
        Baseline [o], [list] before starting the biologic.
        Apart from [o] of [ov], the only finding was [1] of [1v].
        [age]-year-old with jaundice. [o] [ov], [p] [pv], [1] [1v], [2] [2v].
        Repeat [1] in the morning, [o] can wait until the weekend.
        [1] [1v] (L), [o] [ov] (H)
        Labs: [o] [ov] / [1] [1v] / [p] [pv] / [2] [2v]
        Rheumatology wants [o] and [p]; I also need [list].
    """),
    # Supported metrics next to drugs, transfusions, or diet that share their names
    "mixed_trap": _lines("""
        Finished the potassium chloride capsules, so [1] is due in the evening.
        On magnesium oxide twice daily. [1] today was [1v].
        Transfused one unit of red cells, then [1] was [1v].
        Saline drip slowed to [dose] mL per hour, next [1] at noon.
        Takes a calcium supplement for bone health. [list] requested.
        Low-sodium diet explained. [1] [1v].
        Received sodium bicarbonate tablets for a month; [1] now [1v].
        Platelet transfusion arranged for the morning. Before that, check [1].
        Dextrose infusion stopped after [1] reached [1v].
        Calcium gluconate given over ten minutes, [1] [1v] afterwards.
        Sodium phosphate drink stopped. [1] and [2] will be tested on Friday.
        Prescribed amlodipine, a calcium channel blocker, and ordered [list].
        Eats plenty of potassium-containing fruit. We will check [list] next week.
        Restarted oral iron. [1] was [1v] at the last visit.
    """),
    # No laboratory test at all
    "negative_general": _lines("""
        Pain in the [side] shoulder after painting a ceiling. Exercises shown.
        Stitches removed from the [side] forearm, wound healed.
        [age]-year-old here for a travel vaccine before a trip abroad.
        Vision test completed; new glasses recommended.
        He sprained his [side] wrist while skating. Splint applied.
        Slept seven hours and ate a full breakfast.
        Anxiety has eased since she started weekly counseling.
        Requested a letter for the housing office.
        Chest is clear, heart sounds normal, abdomen soft.
        Fell off a ladder, landed on the [side] hip, able to walk.
        MRI of the lumbar spine scheduled for next week.
        Ear wax removed from the [side] ear without discomfort.
        Quit smoking [n] months ago and feels proud of it.
        Physical therapy twice a week for [n] weeks.
        Rash behind the knees, improving with moisturizer.
        The patient missed the appointment and will be rebooked.
        Chest X-ray: no consolidation, no effusion.
        Pulse [dose], temperature 36.8, breathing comfortably.
        Mild sore throat for [n] days, voice hoarse, no trouble swallowing.
        Walking frame adjusted to the correct height.
        Dental abscess on the [side], sent to the emergency dentist.
        Reports ringing in the [side] ear after a concert.
        Consent form signed for the cataract operation.
        Advance directive discussed and copied to the chart.
        Her migraine lasted [n] hours and settled in a dark room.
        Family asked about visiting hours and parking.
        Ultrasound of the thyroid shows a small benign nodule.
        The baby is feeding well and gaining weight.
        Bunion on the [side] foot; wider shoes suggested.
        Reviewed stretching for plantar fasciitis.
        Referred to a sleep clinic because of loud snoring.
        [age]-year-old athlete cleared to return to training.
        Colonoscopy completed, two small polyps removed.
        Contact lens irritation, advised to rest the eyes for [n] days.
        Bed alarm switched on because of fall risk.
        Itchy eyes every spring, uses drops when needed.
        Occupational therapy will visit the home on Friday.
        Mole on the [side] shoulder looks unchanged from the photograph.
        He is anxious about flying and would like advice.
        Bandage changed, no redness, minimal drainage.
        Spirometry performed today with good effort.
        Requests a repeat prescription for his inhaler.
        Patient education: how to use crutches safely.
        Back pain after gardening, better with heat.
        Holter monitor returned and sent for reading.
        Grieving the loss of her husband; support group details given.
        Hearing test shows mild loss on the [side].
        Discharge delayed because transport was not available.
        The [side] ankle is less swollen and he can bear weight.
        Blood pressure [dose] over 70 at home, no dizziness.
        Annual foot check: sensation intact, pulses present.
        Echocardiogram shows normal pumping function.
        Nosebleed stopped after ten minutes of pressure.
        Lives with his brother and works night shifts.
        New mattress has helped her neck stiffness.
        CT of the sinuses requested by the ENT surgeon.
    """),
    # Drugs, transfusions, and diet that contain metric names, without any test
    "negative_trap": _lines("""
        Potassium chloride tablets, [dose] mEq once a day, refilled.
        IV magnesium given for severe asthma in the ambulance.
        Chewable calcium suggested because of thinning bones.
        The surgeon used [n] bags of donor red blood cells in theater.
        Follows a low-potassium diet and avoids oranges.
        Maintenance normal saline changed to [dose] mL per hour after the ward round.
        Packs glucose tablets for long bike rides.
        Sodium bicarbonate [dose] mg three times a day continued.
        Every other Tuesday he receives a platelet transfusion at the day unit.
        Takes milk of magnesia for constipation.
        Calcium gluconate gel applied to the acid burn on the [side] hand.
        Uses a salt substitute that contains potassium.
        Ferrous sulfate [dose] mg with breakfast, stools darker.
        Bowel preparation with a sodium phosphate solution explained.
        Sevelamer, a phosphate binder, taken with meals.
        Prefers calcium-enriched oat milk in coffee.
        Magnesium citrate [dose] mL the evening before the scan.
        Dextrose 5 percent hung at [dose] mL per hour.
        Losartan potassium [dose] mg every morning.
        Cooking class covered herbs as a replacement for table salt.
        Diltiazem, a calcium channel blocker, was stopped for ankle swelling.
        One pack of red cells is on hold in the blood bank.
        Diclofenac sodium gel for the [side] knee.
        Epsom salt baths, which contain magnesium, relax her calves.
        Given a potassium phosphate infusion with her feeding.
        Docusate sodium [dose] mg at bedtime.
        He donates platelets every [n] weeks.
        Levothyroxine sodium to be taken away from calcium pills.
        Cheese and yogurt suggested as calcium sources.
        Chloride-free cleaning solution used around the tube site.
        Sports drinks with added sodium during the marathon.
        Hypertonic saline nebulizer twice daily for cystic fibrosis.
        Drinks sugar-free soda since the dietitian visit.
        Warfarin sodium [dose] mg, same time each evening.
        Magnesium-containing antacid as needed after meals.
        Consent obtained for a red cell transfusion if required.
        Potassium iodide tablets supplied to workers at the power station.
        Heparin sodium flush for the port.
        Leafy greens and nuts encouraged as sources of magnesium.
        A calcium score CT of the heart was booked.
        Aluminum chloride lotion for sweating of the palms.
        Penicillin V potassium [dose] mg for strep throat.
        Phosphate-containing colas should be limited.
        Pantoprazole sodium [dose] mg before breakfast.
        Refused the platelet transfusion on religious grounds.
        Continuous glucose monitor sensor replaced on the [side] arm.
        Peritoneal dialysis bags with low calcium fluid delivered.
        Oral rehydration salts, containing sodium and sugar, sent home with the parents.
        Montelukast sodium [dose] mg nightly for asthma.
        He is allergic to potassium-based preservatives in wine.
        Zoledronic acid infusion after [n] weeks of calcium tablets.
        Blood sugar diary app installed on her phone.
        Effervescent calcium tablets are easier for him to swallow.
        Naproxen sodium [dose] mg for the sprained [side] ankle.
        Lactated Ringer's [dose] mL bolus given in the field.
    """),
    # Only labs outside the 20
    "negative_other_lab": _lines("""
        [o] [ov].
        [o] [ov], [p] [pv].
        [o] was [ov] today.
        Repeat [o] in [n] weeks.
        Please send [o] and [p].
        [o] came back at [ov], lower than last time.
        Awaiting [o].
        [o] is elevated; imaging arranged.
        Rheumatology requested [o] and [p].
        Normal [o], no follow-up needed.
        [o]: [ov]; [p]: [pv]
        The only test ordered was [o].
        Dose adjusted because [o] was [ov].
        [age]-year-old with joint stiffness. [o] and [p] collected.
        Results: [o] [ov] / [p] [pv]
        [o] remained [ov] on two occasions.
        Went over the abnormal [o] result with the patient.
        Persistent cough and fever. [o] sent.
        Her [o] has improved from the spring.
        [o] and [p] were both unremarkable.
        Clinic review: [o] [ov], treatment continued.
        GP asked for advice on [o] of [ov].
        Fasting sample taken for [o] and [p].
        [o] (H) [ov]
        Follow [o] weekly until it settles.
        Monitoring during therapy consists of [o] every [n] months.
        Wound swab and [o] taken from the [side] leg ulcer clinic visit.
        Family history of early heart disease; [o] and [p] checked.
    """),
}

VALIDATION = {
    "short": _lines("""
        Quick look at [1] this evening?
        [1] trending the wrong way.
        [1] ~ [1v] per phone message.
        Doctor informed of the [1] result.
        [1], as expected, was poor.
        The out-of-range [1] could explain it.
        Third [1] this month.
        Collect [1] at bedside.
    """),
    "shorthand": _lines("""
        [1] ~[1v] | [2] ~[2v]
        | [1] | [1v] | [2] | [2v] | [3] | [3v] |
        [1v] [1] * [2v] [2]
        #labs [1] [1v] #labs [2] [2v]
        (a) [1] [1v] (b) [2] [2v] (c) [3] [3v]
        [1] [1v] \\ [2] [2v] \\ [3] [3v] \\ [4] [4v]
    """),
    "sentence": _lines("""
        Ward clerk printed the report and circled [list].
        Nobody has looked at [list] since the weekend.
        My concern is that [1], reported as [1v], was measured on an old sample.
        Before he flies home, his own doctor should verify [list].
        Numbers read back to me by the technician: [listv].
        If [1] is still [1v] by midnight, wake the consultant.
        They kept her in for one more night purely because of [list].
        Among the investigations, [list] stood out.
        Case for the student round: a patient whose report showed abnormal [list].
        Grandfather has been told to bring the slip for [list] to the front desk.
        Between the two visits, [1] moved to [1v].
        I would be grateful if you could measure [list] at your surgery.
        Drowsy after a barbecue; paramedics handed over [listv].
        Remote monitoring team documented [listv].
        Swimming coach noticed pallor, hence the request for [list].
        Fourteen hours into the shift I was finally given [listv].
    """),
    "long": _lines("""
        Seen at the walk-in center on a Sunday. She had been cleaning out a garage in the heat and developed a pounding headache. There was no vomiting. Neck movements were free. The machine on site produced [listv]. She was happy to go home with her partner and will see her own doctor on Tuesday.
        Letter to the school. This boy has been under our care since he was four. He takes part in all sports and carries a plan for emergencies. At this term's visit his height and weight followed the same curve as before. [list] formed part of the review and nothing needs to change in the classroom.
        Handover at 20:00. Bed 12 is a retired sailor waiting for a scan. He dislikes the hospital food and has been living on biscuits. The sister on the late shift rang the laboratory and wrote down [listv]. Nothing is outstanding except the porter and a clean gown.
        An interpreter joined us by video. The couple run a bakery and rarely take time off. He described tingling fingers and a heavy feeling in the thighs after long nights. Strength was full when tested. I ordered [list] to decide what comes next, and they chose a morning slot.
        Research nurse visit [n]. Questionnaires were completed in twenty minutes. The participant had no new complaints and returned the unused capsules. Tubes were labelled for [list] and placed on ice. Travel costs were refunded and the next date was fixed.
        Summary for the insurer. The claimant slipped on wet tiles in March and was off work until May. By then the bruising had gone. During the stay the file records [listv], none of which altered the outcome. In my opinion no lasting harm resulted.
    """),
    "mixed_other_lab": _lines("""
        The request form lists [o], [1] and, in pencil, [p].
        Ignore the [o]; what matters tonight is [1] at [1v].
        First tube for [o], second tube for [list].
        Both [o] ([ov]) and [1] ([1v]) were phoned through at dusk.
        Private clinic bundle: [o] [ov] | [1] [1v] | [2] [2v].
        He brought a screenshot showing [1] [1v] beside [o] [ov].
    """),
    "mixed_trap": _lines("""
        Her drip contains potassium, so the registrar wants [1] again at ten.
        After the second bag of blood, the machine showed [1] [1v].
        Swallowed his calcium pills late; [1] had already been taken.
        Swap the sodium-free bread back once [1] is above [1v].
    """),
    "negative_general": _lines("""
        Tripped over the dog and grazed her [side] elbow.
        Wants to talk about contraception at the next visit.
        Snores less since he lost weight.
        The porter took him down for a scan at [n] o'clock.
        No new complaints; cards were played with the other residents.
        Lost her hearing aid somewhere in the day room.
        Burnt the roof of his mouth on pizza.
        A dog bite on the [side] calf, cleaned and left open.
        Twin boys, both crawling, parents exhausted but coping.
        Splinter removed under a magnifying lamp.
        Voice therapy exercises practiced for [n] minutes.
        Mother asks if swimming is allowed with grommets.
        Stopped cycling to work after the clocks changed.
    """),
    "negative_trap": _lines("""
        The cupboard is full of unopened calcium chews.
        Bag of platelets expired before it could be used.
        Magnesium spray bought online for restless legs.
        Dissolve one potassium sachet in half a glass of water.
        Crackers without added sodium were on the lunch tray.
        Chewed two glucose sweets halfway round the golf course.
        Porter collected the red cells from the fridge at [n].
        Alendronate sodium [dose] mg every Sunday, sitting upright.
        Phosphate-free washing powder made no difference to the eczema.
        Bicarbonate of soda toothpaste is making his gums sore.
        Cooks with rock salt and refuses to change.
        Swapped the magnesium pills for prunes.
    """),
    "negative_other_lab": _lines("""
        Nothing came of the [o] in the end.
        [o] ~ [ov], filed without comment.
        Courier picked up the tube for [o].
        Is [o] of [ov] worth a referral?
        The specialist ordered [o] and nothing else.
        Paper copy of [o] and [p] handed to the patient.
        [o] doubled between January and June.
        | [o] | [ov] | [p] | [pv] |
        Overseas report translated: [o] [ov].
    """),
}
