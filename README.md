# Fatima — Emirati AI Voice Assistant

A voice assistant built for Emirati homes, spoken to as **"يا فاطمة."** Designed around real Emirati dialect (not just MSA with a Gulf accent), with a strong focus on elderly users — Quran playback, patient companionship, and everyday agent tasks like phone calls and appointment booking.

## Status
**Mac prototype; not a public app release.** A newer local build on Apple Silicon includes a voice interaction loop with push-to-talk and an experimental Emirati wake phrase. The Mac detects the wake phrase locally; the prototype uses a configured speech provider for the active request. This repository documents the design. The current Mac source and any personal recordings or logs are not included here.

## Docs
- [`docs/technical-plan.md`](docs/technical-plan.md) — architecture, ASR/TTS strategy, the Ramsa Lab dialect module integration, LLM/dialogue design, privacy & UAE regulatory notes, hardware, and the phased roadmap.

## Roadmap snapshot
1. Integrate & benchmark the Ramsa Lab Emirati voice module
2. Build a minimum conversation loop (wake word → ASR → LLM → TTS), no hardware
3. Design Quran & companionship conversation behavior
4. Test with real elderly Emirati speakers, log corrections
5. Fine-tune on that correction data
6. Move to real hardware (MVP pilot)
7. Add agent capabilities — calls, bookings, reminders
8. Scale

Full detail in the technical plan doc above.

## Contributing
The project is still experimental and is not currently accepting external contributions.
