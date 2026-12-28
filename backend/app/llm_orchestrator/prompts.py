"""Prompt templates (parameterized slots) for the LLM Orchestrator (spec §8).

Every template has named slots filled at call time. Slovak-language by default
to match the Slovak B2B context.
"""

# Lead scoring — exact spec text (§8).
LEAD_SCORING_TEMPLATE = """Ohodnoť obchodný záujem zákazníka. Vráť iba celé číslo od 0 do 100.
Odmietnutie = 0 až 20. Neznámy záujem = 40 až 50. Žiadosť o cenovú ponuku = 70 až 90.
Firma: {company_profile}
Kontakt: {contact_profile}
Aktivita: {recent_activity}
Skóre:"""


PRE_MEETING_INSIGHTS_TEMPLATE = """Na základe profilu firmy {company_profile} a nedávnej aktivity {recent_activity}
priprav 5 stručných postrehov pred obchodným hovorom v slovenskom B2B kontexte. Zameraj sa na:
- Pain points odvetvia
- Vhodnú konverzačnú skratku
- 2 relevantné otázky
- Rižiká a ako im predísť"""

EMAIL_GENERATION_TEMPLATE = """Napíš profesionálny, stručný B2B email v slovenčine.
Príjemca: {contact_profile}
Cieľ: {email_goal}
Tón: {tone}
Požiadavka: vygeneruj predmet (Subject) a telo emailu (max 120 slov)."""

CALL_SUMMARIZATION_TEMPLATE = """Prepis hovoru: {transcript}
Čo chce klient a čo mu bolo prisľúbené? Odpovedz po slovensky dvoma krátkymi vetami iba podľa prepisu. Nevymýšľaj fakty ani percentá."""
