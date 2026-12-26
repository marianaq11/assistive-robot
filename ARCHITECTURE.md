# Assistive Robot — Architecture and Milestone Roadmap

**Montclair State University · Robotics competition**  
**Milestone 1:** stationary, software-only object-location assistant  
**Hardware status:** listed for integration planning only; components are not wired or tested in this milestone.

## 1. Purpose and scope

Help a person find an everyday object by recalling where it was **last seen**. Start with a keyboard-friendly simulation that runs offline on a laptop. It must never claim an object is currently at a location merely because it was recorded there in the past.

The first deliverable is a working software prototype, not a finished physical robot, medical device, or safety monitor. Voice, real camera recognition, and autonomous movement are later milestones.

## 2. System architecture

```text
PHASE 1 — SOFTWARE ONLY
─────────────────────────────────────────────────────────────
Manual entry / simulated detector
                    │
                    ▼
         Candidate observation
   (label, location, confidence, source)
                    │
                    ▼
     Human confirmation or correction
             │                 │
          Accept             Reject
             │                 └── No saved change
             ▼
      Local item memory (SQLite)
             │
             ▼
      Lookup / last-seen reminder
      (timestamp and source when known)


FUTURE — HARDWARE INTEGRATION, NOT YET VERIFIED
─────────────────────────────────────────────────────────────
Camera / microphone ──► verified capture/audio adapters
                                    │
                                    ▼
                          Raspberry Pi
                recognition, memory, user interface
                       │                      │
                     Audio                  Device
                     output                 commands
                       │                      │
                Amplifier/speaker     Embedded controller
                                              │
                                     Motor driver / chassis
```

*The diagram shows logical responsibilities, not electrical wiring. Capture, communications, power, and peripheral interfaces must be selected and verified against the actual hardware documentation before connection.*

### Software boundaries

| Module | Responsibility |
|---|---|
| Input adapter | Accepts manual entries or deterministic simulated detection candidates; does not directly modify storage. |
| Observation policy | Validates the label and location, records candidate confidence and provenance, and requests explicit confirmation. Rejected candidates leave stored data untouched. |
| Memory | SQLite stores the latest confirmed location by normalized item name. Existing records remain usable; absent historical timestamps stay unknown. |
| Lookup interface | Returns a last-seen location or clear “no location recorded” message. Preserve the existing manual entry and lookup workflow. |
| Future adapters | Replace the simulator with separately verified camera/audio inputs or hardware communication without changing the memory policy. |

An observation is a candidate, not proof. Labels and locations should be trimmed and nonempty; item lookup is case-insensitive. A simulated confidence value is optional evidence from a fixture, not a claim of measured recognition accuracy. Only a confirmed observation may update the last-seen record.

## 3. Hardware integration boundary

The Raspberry Pi is the intended high-level computing platform. Camera, audio, communication and embedded control are separate adapters to be implemented only after actual electrical interfaces, compatibility, and mentor-approved lab procedures are verified. The simulation does not supply wiring, pin assignments or motor commands. No physical parts have been integrated or tested in this milestone.

## 4. Milestone 1 acceptance criteria

- [ ] A user can record an item and a location manually, then look it up.
- [ ] A simulated detection presents a label, location, and clearly identified simulated confidence/source where applicable.
- [ ] Confirming a candidate saves the last-seen record; rejecting it leaves the old record unchanged.
- [ ] Blank input, invalid confidence, and other invalid candidates do not mutate memory.
- [ ] Item lookup is case-insensitive; a confirmed update returns the newest confirmed location.
- [ ] Saved records persist across program restarts, and unknown items return a helpful response.
- [ ] The interface consistently qualifies the location as “last seen,” not a guarantee that the object is there.
- [ ] Software runs without GPIO, camera, microphone, motor hardware, or network access.
- [ ] Existing storage is not silently discarded or relabeled with fabricated timestamps.
- [ ] A separate test run checks normal, rejection, validation, persistence, and unknown-item cases against a temporary sample database.

These are acceptance targets. Actual implementation and test results must be recorded in the software test report before calling any criterion passed.

## 5. Privacy, accessibility, and safe use

- Use fictional sample data until the team defines a consent and data-handling agreement. Store only the item information needed for the demonstration.
- Keep software and database local. No cloud calls, remote uploads, or stored camera images/audio in Milestone 1. Do not commit the working database to Git.
- Make confirmation easy to understand, keyboard-accessible, and conservative (no automatic acceptance). Use text rather than color alone to communicate confidence or errors.
- Permit manual correction and clear “unknown” responses. Explain that an object may have moved since the record was made.
- Start future camera trials with a stationary robot, consented test objects, and a controlled environment. Disable movement until a separate supervised physical safety review and test plan are complete.
- Treat this as an assistive prototype, not a substitute for human care, supervision, or emergency services.

## 6. Engineering team and review gates

| Role | Deliverable |
|---|---|
| Project lead | Priorities, acceptance criteria, decisions, and final review; understands and can explain the result. |
| Systems/accessibility designer | Interface contracts, interaction flow, scope, privacy and safety requirements. |
| Software engineer | Implement the local prototype and isolated unit/integration tests on a feature branch. |
| AI engineer | Later evaluate real object recognition against a labeled stationary test set; record correct, incorrect, and missing suggestions. |
| Embedded engineer | Later verify board/peripheral interfaces and implement device drivers after mentor review. |
| Independent tester | Test the actual entry point using fresh sample data; report failures with reproducible steps rather than relying on developer claims. |
| Integration engineer | Combine verified modules, prepare installation and demonstration instructions, and check the end-to-end build. |

**Workflow:** define contract → implement on feature branch → run developer tests → independent QA gate → fix/retest → project-lead review → approved integration. Do not merge into the existing main branch before review. Use a pull request, record decisions, and keep real hardware validation separate from software test results.

## 7. Roadmap toward the April competition

1. **Milestone 1 — now:** local object-memory software and deterministic simulation, with acceptance tests.
2. **Milestone 2 — component bench validation:** verify actual boards, camera capture, audio paths, power, and communication separately under mentor-approved procedures. Select real recognition and audio adapters only after interfaces are confirmed.
3. **Milestone 3 — stationary demo:** integrate live object recognition and local item memory; measure incorrect/missing suggestions and test confirmation, corrections, privacy, and failure behavior. Voice interaction may be added after the core flow works.
4. **Milestone 4 — physical integration:** design a supervised safety and movement test plan with the mentor; validate emergency stop and obstacle handling before attempting autonomous mobility. Document limitations and demonstrate only verified functions.

**Success:** a repeatable, honestly documented demonstration with independently verified software first, then physical functionality verified on the actual hardware.
