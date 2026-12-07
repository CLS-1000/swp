# [Service Plan — Hiss under boost (boost leak)]

**Vehicle:** 2007 Audi A4 2.0T quattro (B7), 6-speed manual  
**Pack:** `boost_leak_hiss`

Start at step one and follow the arrow under each step to the next one. Every step ends at a fix or at another step, so you only repair the part that actually failed.

## [Before You Start]

**Tools:**

- Jack and jack stands, or ramps
- Wheel chocks
- Torx and flathead screwdrivers
- Flashlight
- Spray bottle of soapy water
- Boost leak tester (see below)

1. Build a boost leak tester from hardware-store parts: a PVC or rubber cap that fits the turbo inlet (measure the opening first), a tire valve stem pushed through a hole drilled in the cap, and a hose clamp to hold the cap on. A ready-made tester for your engine also works.
2. Let the engine cool completely before you start.
3. Chock the wheels that stay on the ground.
4. Plan the leak-test pressure: at least 5 psi, and never more than the boost your turbo makes [The Drive, boost leak test guide]. If your service manual gives a different value, use the manual's.

## [Diagnosis Flowchart]

The same steps as below, drawn from the step graph. Follow the arrows; every path ends at a fix or a stop.

```mermaid
flowchart TD
    S1["Step 1: All codes recorded"]
    S2["Step 2: Hiss follows boost"]
    S3["Step 3: Intake side disconnected, cracked or blocked"]
    S4["Step 4: Leak found on the pressure test"]
    S5["Step 5: Bubbles at an intercooler coupler or clamp"]
    S6["Step 6: Bubbles at the charge pipe or throttle body joint"]
    S7["Step 7: Bubbles or hiss at the diverter valve"]
    S8["Step 8: Bubbles at the intercooler tanks or core"]
    S1 -->|Yes| S2
    T_CAPTURE_DTCS["Stop: DTCs not captured yet."]
    S1 -->|No| T_CAPTURE_DTCS
    S2 -->|Yes| S3
    T_NOT_BOOST["Stop: The noise doesn't follow boost, so this is probably not a charge-air leak."]
    S2 -->|No| T_NOT_BOOST
    T_FIX_INTAKE(["Fix: Intake Disconnected or Blocked"])
    S3 -->|Yes| T_FIX_INTAKE
    S3 -->|No| S4
    S4 -->|Yes| S5
    T_NO_LEAK_FOUND["Stop: The charge system holds pressure with no leak found."]
    S4 -->|No| T_NO_LEAK_FOUND
    T_FIX_COUPLER(["Fix: Coupler or Clamp"])
    S5 -->|Yes| T_FIX_COUPLER
    S5 -->|No| S6
    T_FIX_CHARGE_PIPE(["Fix: Charge Pipe to the Throttle Body"])
    S6 -->|Yes| T_FIX_CHARGE_PIPE
    S6 -->|No| S7
    T_FIX_DV(["Fix: Diverter Valve"])
    S7 -->|Yes| T_FIX_DV
    S7 -->|No| S8
    T_FIX_INTERCOOLER(["Fix: Cracked Intercooler"])
    S8 -->|Yes| T_FIX_INTERCOOLER
    T_LEAK_ELSEWHERE["Stop: There's a leak, but not at the usual spots."]
    S8 -->|No| T_LEAK_ELSEWHERE
```

## [Diagnosis]

### [Step 1 — All codes recorded]

Scan every module and write down all stored and pending codes. Underboost codes back up a boost leak; lean codes point more toward a vacuum or PCV leak after the throttle. Do not clear anything. Have you recorded every code from every module?

**Safeguard:** Do not disconnect the battery or clear codes until every DTC is recorded.

- **Yes** → go to step 2
- **No** → stop: DTCs not captured yet. Pull and record codes from every module before anything else.

### [Step 2 — Hiss follows boost]

On a test drive, does the hiss come on only when you accelerate, stop the moment you lift off the gas, and stay quiet at idle?

**Safeguard:** Have a helper listen, or listen yourself only where it's safe and legal. Don't do hard pulls on a suspected leak.

- **Yes** → go to step 3
- **No** → stop: The noise doesn't follow boost, so this is probably not a charge-air leak. Check for an exhaust leak at the downpipe and flex section, a loose wheel well liner, or the PCV system next.

### [Step 3 — Intake side disconnected, cracked or blocked]

Before any pressure test, look at the intake side: follow the pipe from the airbox and filter to the turbo inlet. Is any section disconnected, cracked or loose at a clamp, or is the filter or airbox packed with leaves or debris? A gap here makes a loud sucking hiss under boost.

**Safeguard:** Engine off and cool. Don't run the engine with the intake open or the filter out.

- **Yes** → go to [Fix: Intake Disconnected or Blocked]
- **No** → go to step 4

### [Step 4 — Leak found on the pressure test]

Engine cold and off. Take the intake pipe off the turbo inlet, cap the inlet with a leak tester, and pressurize to the test pressure you picked in preparation: at least 5 psi, and never more than the boost your turbo makes [The Drive, boost leak test guide], unless your service manual says otherwise. Then disconnect the air source and watch the gauge: a slow drop of about 1 psi per second [The Drive, boost leak test guide] is normal. Is there a loud hiss or a faster drop?

**Safeguard:** Engine off the whole time. Never go above your service manual's test pressure or the boost your turbo makes, whichever is lower, and keep your face away from the couplers while pressurized.

- **Yes** → go to step 5
- **No** → stop: The charge system holds pressure with no leak found. Recheck the coupler clamps under load, then look at the exhaust side and the turbo itself.

### [Step 5 — Bubbles at an intercooler coupler or clamp]

Reconnect the air source and hold the system at your test pressure for every bubble check, since it bleeds down within seconds once disconnected. Your car may have more than one intercooler: two side-mount intercoolers, one behind each front corner [1A Auto, B7 A4 intercooler replacement; B7 A4 2.0T; check your own car]. Get access to each intercooler and its couplers, usually by folding back the wheel well liner on that side. Spray soapy water on every coupler and clamp, including the pipe that joins the intercoolers if there are two. Any bubbles?

**Safeguard:** Car on jack stands if you're under it, never just the jack.

- **Yes** → go to [Fix: Coupler or Clamp]
- **No** → go to step 6

### [Step 6 — Bubbles at the charge pipe or throttle body joint]

With the system still held at test pressure, follow the charge pipe from the last intercooler up to the throttle body and spray every joint, molded seam and O-ring connection. Any bubbles?

**Safeguard:** Don't pry on the plastic pipe while it's pressurized.

- **Yes** → go to [Fix: Charge Pipe to the Throttle Body]
- **No** → go to step 7

### [Step 7 — Bubbles or hiss at the diverter valve]

With the system still held at test pressure, spray the diverter or blow-off valve, around its mounting face and body. Any bubbles or hiss?

**Safeguard:** Disconnect the battery before you unplug or remove the valve.

- **Yes** → go to [Fix: Diverter Valve]
- **No** → go to step 8

### [Step 8 — Bubbles at the intercooler tanks or core]

With the system still held at test pressure, spray both plastic end tanks of every intercooler, the seams where the tanks meet the core, and the core face you can reach. Any bubbles?

**Safeguard:** Look for an oily film too: old cracks often show as oil residue before they bubble.

- **Yes** → go to [Fix: Cracked Intercooler]
- **No** → stop: There's a leak, but not at the usual spots. Spray every other joint from the turbo outlet to the intake manifold, including vacuum lines and sensor ports.

## [Fixes]

### [Fix: Intake Disconnected or Blocked]

Intake side is open or blocked. Clear the debris, check the turbo inlet for damage, reconnect the intake properly, then retest.

**Parts:**

- Air filter, if it's torn or packed with debris
- Intake coupler or clamp, if the old one is cracked or worn

**Donor Cars:**

- Intake pipe or coupler (same body and engine):
  - Audi A4 (Conv), 2005–2009 — 2.0T FSI (BPG/BWT) — B7 sedan/Avant/Cabrio [compiled]
  - Audi A4 (4d,SW,Cnv), 2005–2008 — 2.0T FSI (BPG/BWT) — B7 sedan/Avant/Cabrio [compiled]
- Air filter and clamps: not car-specific. Buy new.

Donors come from shared body and engine-family data, not a parts catalog. Check the part number on the donor part against yours before you buy or pull it.

**Tools:**

- Screwdriver or socket for the intake clamps
- Flashlight
- Shop vacuum
- MAF sensor cleaner, if the sensor is dirty

1. Remove all leaves and debris from the airbox, the filter and the whole intake pipe down to the turbo inlet. Replace the filter if it's torn or packed.
2. With the engine off and cold, take the pipe off the turbo inlet and look at the compressor wheel with a flashlight. The blades should have clean, sharp edges with no nicks or bent tips.
3. Spin the compressor wheel by hand. It should turn smoothly with no rubbing and no real side-to-side play. If it's damaged or rubs, stop and have the turbo checked before driving.
4. If the gap was after the MAF sensor and the sensor looks dirty, clean it with MAF cleaner only. Never touch the sensing element.
5. Reconnect every intake section so it's fully seated on both ends, with the clamps tight. Replace any cracked coupler or worn clamp, since that's usually how a pipe comes off.
6. Clear the codes and test drive. If the hiss is gone and power is normal, you're done. If it still hisses under boost or feels weak, come back and run the pressure test.

**Time:** about 15–60 minutes

### [Fix: Coupler or Clamp]

Leak is at an intercooler coupler or clamp. Replace the coupler and clamps, clean the oil off both pipe ends, seat each clamp just behind the pipe bead, then retest.

**Parts:**

- Matching intercooler coupler (OEM or silicone)
- New clamps (T-bolt clamps hold better than stock)

**Donor Cars:**

- Intercooler coupler (same body and engine):
  - Audi A4 (Conv), 2005–2009 — 2.0T FSI (BPG/BWT) — B7 sedan/Avant/Cabrio [compiled]
  - Audi A4 (4d,SW,Cnv), 2005–2008 — 2.0T FSI (BPG/BWT) — B7 sedan/Avant/Cabrio [compiled]
- Clamps: not car-specific. Buy new.

Donors come from shared body and engine-family data, not a parts catalog. Check the part number on the donor part against yours before you buy or pull it.

**Tools:**

- Screwdriver or socket for the clamps
- Brake cleaner and a rag

1. Release the leak-tester pressure and disconnect the air supply before you loosen or remove anything.
2. Take a phone photo of how the coupler is turned and where each clamp sits.
3. Loosen both clamps and work the coupler off. If it's stuck, twist it while pulling.
4. Wipe the oil off both pipe ends with brake cleaner and a rag. Oil makes couplers slide off under boost.
5. Check the pipe ends for cracks while they're exposed.
6. Slide the new coupler on, push it all the way onto each pipe, and set each clamp just behind the raised bead on the pipe.
7. Tighten firmly without crushing the coupler. Recheck silicone couplers after a few drives.
8. Re-run the leak test.

**Time:** about 30–60 minutes

### [Fix: Charge Pipe to the Throttle Body]

Leak is at the charge pipe to the throttle body. Replace the O-ring and clip, or the whole pipe if it's cracked, make sure it seats and locks, then retest.

**Parts:**

- New charge pipe, or just its O-ring and retaining clip if those are what's leaking

**Donor Cars:**

- Charge pipe (same body and engine):
  - Audi A4 (Conv), 2005–2009 — 2.0T FSI (BPG/BWT) — B7 sedan/Avant/Cabrio [compiled]
  - Audi A4 (4d,SW,Cnv), 2005–2008 — 2.0T FSI (BPG/BWT) — B7 sedan/Avant/Cabrio [compiled]
- O-ring and clip: not car-specific. Buy new.

Donors come from shared body and engine-family data, not a parts catalog. Check the part number on the donor part against yours before you buy or pull it.

**Tools:**

- Flathead screwdriver for clips
- Clean engine oil for the O-ring

1. Release the leak-tester pressure and disconnect the air supply before you loosen or remove anything.
2. Remove the engine cover and follow the pipe from the intercooler up to the throttle body.
3. Unplug any sensor on the pipe and pop off any clips holding it.
4. Release the clip or clamp at the throttle body end and pull the pipe straight off.
5. Check the pipe for cracks, especially at molded joints and brackets, and check the O-ring for flat spots or tears.
6. Replace the O-ring (lightly oiled) or the whole pipe. Push it in until it seats fully and the clip locks.
7. Re-run the leak test.

**Time:** about 30–90 minutes

### [Fix: Diverter Valve]

Leak is at the diverter valve. Replace it with the updated OEM valve or an aftermarket metal-piston valve, tighten its fasteners evenly and only snug, then retest.

**Parts:**

- New diverter valve: the updated OEM piston valve (06H145710D [ECS Tuning, B7 A4 2.0T diverter valves; listed for the B7 A4 2.0T; check fitment for other cars]) or an aftermarket metal-piston valve
- Or a diaphragm rebuild kit for the original valve

**Donor Cars:**

- Diverter valve (same engine family):
  - Audi A4 (Conv), 2005–2009 — 2.0T FSI (BPG/BWT) — B7 sedan/Avant/Cabrio [compiled]
  - Audi A4 (4d,SW,Cnv), 2005–2008 — 2.0T FSI (BPG/BWT) — B7 sedan/Avant/Cabrio [compiled]
  - Audi A3 (SW), 2006–2008 — 2.0T FSI (BPY) [compiled] Different engine code (BPY vs your BPG/BWT): match the part number first.
  - Volkswagen Eos (Conv), 2007–2012 — 2.0T (BPY) [compiled] Different engine code (BPY vs your BPG/BWT): match the part number first.
  - Volkswagen GTI (3d,5d), 2006–2008 — 2.0T FSI (BPY) [compiled] Different engine code (BPY vs your BPG/BWT): match the part number first.
  - Volkswagen Jetta (4d), 2006–2008 — GLI / 2.0T only (BPY) [compiled] Different engine code (BPY vs your BPG/BWT): match the part number first.
  - Volkswagen Passat (4d,SW), 2006–2008 — 2.0T option (BPY) [compiled] Different engine code (BPY vs your BPG/BWT): match the part number first.

Donors come from shared body and engine-family data, not a parts catalog. Check the part number on the donor part against yours before you buy or pull it.

**Tools:**

- 5 mm Allen key, long reach or with a short extension [DAP, 2.0T diverter valve DIY; 2.0T FSI/TSI with the factory K03 turbo]

1. Release the leak-tester pressure and disconnect the air supply before you loosen or remove anything.
2. Disconnect the battery's negative terminal.
3. Remove whatever blocks access to the valve, such as the engine cover and intake pieces.
4. Unplug the valve's electrical connector.
5. Remove the valve's mounting bolts (three bolts [DAP, 2.0T diverter valve DIY; 2.0T FSI/TSI with the factory K03 turbo]) and pull it straight out.
6. Inspect the diaphragm. If it's torn or stretched, this is your leak.
7. Clean the mounting face and fit the new valve with its gasket or O-ring seated.
8. Tighten the bolts evenly to 7 Nm [DAP, 2.0T diverter valve DIY; 2.0T FSI/TSI with the factory K03 turbo]. They thread into the turbo housing and strip easily if overtightened.
9. Plug the connector back in, reconnect the battery, and re-run the leak test.

**Time:** about 30–60 minutes

### [Fix: Cracked Intercooler]

An intercooler tank or core is cracked. Replace that intercooler with new couplers and clamps. Many cars need the front bumper cover off for this. Retest before closing up.

**Parts:**

- New intercooler for the side that's cracked (OEM or same-type aftermarket)
- New couplers and clamps while it's out

**Donor Cars:**

- Intercooler (same body and engine):
  - Audi A4 (Conv), 2005–2009 — 2.0T FSI (BPG/BWT) — B7 sedan/Avant/Cabrio [compiled]
  - Audi A4 (4d,SW,Cnv), 2005–2008 — 2.0T FSI (BPG/BWT) — B7 sedan/Avant/Cabrio [compiled]
- Couplers and clamps: not car-specific. Buy new.

Donors come from shared body and engine-family data, not a parts catalog. Check the part number on the donor part against yours before you buy or pull it.

**Tools:**

- Socket set
- Torx bits
- Trim-clip removal tool
- Torque wrench for the lug nuts

1. Release the leak-tester pressure and disconnect the air supply before you loosen or remove anything.
2. Disconnect the battery's negative terminal.
3. Raise the car onto jack stands and remove the wheel on the side of the cracked intercooler.
4. Remove the wheel well liner and the lower splash shield.
5. Remove the front bumper cover if your car needs it for access. Look up the bumper-cover removal for your model.
6. Loosen the couplers on both intercooler ends and pull them off.
7. Remove the intercooler's mounting bolts and brackets, then work it out. Watch for sensor lines and brackets nearby.
8. Move any brackets or rubber mounts over to the new intercooler.
9. Install it with new couplers and clamps on clean, oil-free pipe ends.
10. Re-run the leak test before closing everything up.
11. Reinstall the bumper cover, splash shield, liner and wheel. Torque the lug nuts to spec in a star pattern, then lower the car.
12. Reconnect the battery's negative terminal.

**Time:** about 2–4 hours

## [Other Outcomes]

- From step 1: DTCs not captured yet.
- From step 2: The noise doesn't follow boost, so this is probably not a charge-air leak.
- From step 4: The charge system holds pressure with no leak found.
- From step 8: There's a leak, but not at the usual spots.

## [After Any Fix]

1. If you ran the pressure test: release the tester pressure, remove the leak tester, and refit the intake pipe to the turbo inlet with its clamp tight.
2. Reinstall the engine cover and anything else you removed, and make sure the battery is reconnected.
3. Clear the codes with a scanner or VCDS.
4. Test drive and listen. The hiss should be gone.
5. If you can log data, do a pull in a middle gear and check that actual boost tracks requested boost.
6. Recheck the clamps after your next few drives.

## [Sources]

Every number in the steps comes from one of these sources. Repair times are rough DIY estimates, not cited. Check each number against your own vehicle before relying on it.

- **The Drive, boost leak test guide**: https://www.thedrive.com/guides-and-gear/how-to-perform-a-boost-leak-test
- **ECS Tuning, B7 A4 2.0T diverter valves**: https://www.ecstuning.com/Audi-B7_A4-FWD-2.0T/Engine/Turbocharger/Diverter_Valve/
- **DAP, 2.0T diverter valve DIY**: https://shopdap.com/blog/post/how-to-check-install-20t-tsi-dv-diverter-valve.html
- **1A Auto, B7 A4 intercooler replacement**: https://www.1aauto.com/front-lock-carrier-service-position-plus-04-09-audi-a4-b7/video/46604
