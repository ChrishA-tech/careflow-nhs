# CareFlow NHS — One-page summary

*Prepared 28 November 2026, from the 24-page blueprint at `careflow-nhs-blueprint.pdf`.
Figures verified 28 November 2026 against NHS England statistics published 12 November 2026.
See `figures-verified-2026-11-28.md` next to the blueprint for sources and caveats.*

## The idea in one line

One agentic LLM care navigator that cuts patient waits by fixing flow — queues,
wrong referrals, empty slots and blocked beds — across GP, A&E and elective care,
without replacing doctors.

## The problem (England)

- **Referral to treatment, September 2026:** 7.4 million pathways waiting
  (~6.2 million patients); 65.8% within 18 weeks against the 92% standard;
  median wait 12.2 weeks.
- **A&E, October 2026:** 2,500,999 attendances; 74.0% within 4 hours against
  the 95% standard (60.1% at major Type 1 departments); 57,840 waits of over
  12 hours from decision to admit.
- Caveats: England only, not the whole UK; RTT counts pathways, not people;
  six trusts did not submit September RTT data (totals include estimates).
  Next releases (October RTT, November A&E) are due in December 2026 —
  re-check the figures before quoting after then.

## How it works

- **One orchestrator LLM**, UK-hosted, fine-tuned on NHS pathways, NICE
  guidance and NHS 111 / GP triage protocols, retrieving from live NHS
  sources rather than relying on memory alone. It plans, reasons and
  explains; it never acts alone on clinical risk.
- **Eight specialist agents:** Triage, Scheduling, A&E Flow, Capacity,
  Discharge, Diagnostics, Communications, Safety.
- **330 skills in 12 groups** (CF-01 to CF-12), from intake and triage
  through beds, diagnostics, pharmacy, staffing, transport, forecasting
  and safety/compliance — each with inputs, checks and fallbacks.
- **Ten-step patient journey:** first contact → triage → earliest suitable
  slot across trusts → live wait updates → A&E streaming and 4-hour clock
  tracking → parallel diagnostics → bed and discharge planning from
  admission → follow-up, meds and transport → every step written back to
  the EPR in FHIR R4.

## Safety: error handling and learning

- **Five layers on every skill:** prevent, detect, contain, recover,
  escalate — no silent failure. The LLM escalates when under 85%
  confident on a triage or booking decision.
- **Four escalation levels:** auto-fix → agent retry → human clinician /
  admin in under 5 minutes for urgent cases → full safe-stop.
- **Weekly learning loop:** root-cause analysis, error rate per 1,000
  journeys, time to detect and recover, bias analysis by age, ethnicity,
  language, disability and postcode, and a skill-level report on which of
  the 330 skills fail most and why. Fixes are re-tested and released only
  after Safety Agent sign-off.
- **Governance:** DPIA, UK GDPR, DCB0129 / DCB0160 clinical safety cases,
  MHRA review if it counts as medical software, human-in-the-loop for all
  clinical decisions.

## Rollout

Pilot in one trust for 3 months — GP + A&E + discharge only — then add
diagnostics and elective scheduling. Measured on median wait, % within
18 weeks, % within 4 hours in A&E, DNA rate, bed occupancy and ambulance
handover time. No headline cost figure is in the blueprint; costs need
bottom-up building for a specific pilot trust.

## What this summary is for

A shareable, one-page version of the blueprint for a first conversation —
with a trust, a colleague or a potential collaborator. The full 24-page
blueprint holds the complete skill catalogue, error taxonomy, integration
detail and pilot plan.

## Possible next steps (not yet chosen)

1. Build a working prototype skeleton (LangGraph orchestrator + triage /
   scheduling / A&E agents with skill contracts, on synthetic data).
2. Turn the blueprint into a one-trust pilot proposal / pitch.
3. Add a citations page to the blueprint itself.
