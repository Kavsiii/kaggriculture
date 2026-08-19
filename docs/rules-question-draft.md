# Draft forum post — rating path-dependence and rule 3.14(a)

Status: DRAFT, not posted. Publishing requires explicit approval.
Target: official Kaggriculture competition discussion forum.
Revised 2026-08-19 after reading topics 731587, 731953 and 734000.

---

**Title:** Does the final Bradley-Terry tournament remove entry-path advantage? (and a 3.14(a) clarification)

**Body:**

Hi @bovard — two questions, the first of which I think matters for how everyone
should spend the remaining weeks.

**1. Does the final Bradley-Terry tournament actually equalise entry-path luck?**

In discussion 734000 a competitor reported submitting two byte-identical agents
two hours apart and seeing them settle roughly 1,400 points apart. We ran the
same test at a much smaller scale — identical bundle, submitted twice — and saw
a 108-point gap. So the effect seems real and reproducible, if variable.

You've said (discussion 731587) that the single Bradley-Terry tournament over
the two post-deadline weeks is intended to reduce "hot streaks". The part we
can't work out is whether it can. Matchmaking pairs agents by current rating, so
a lucky agent and an unlucky but identical agent spend those two weeks playing
largely disjoint opponent pools. If those pools overlap only weakly, the
comparison graph may be too sparsely connected for Bradley-Terry to place the
two on a common scale, and the entry-path advantage would survive the refit
rather than being removed by it.

Concretely: does the final tournament schedule any games specifically to connect
rating strata, or does it fit on whatever pairings ordinary matchmaking happens
to produce? If it's the latter, is repeatedly resubmitting an identical agent
until it draws a favourable early trajectory an intended part of the game? We'd
rather know than guess, because the two answers imply very different uses of the
remaining submission budget.

**2. Rule 3.14(a) and replayed action sequences.**

Could you clarify how "own original work" applies to agents that replay a
recorded action sequence rather than compute actions at runtime? Three cases
that seem different to us:

- replaying a sequence transcribed from **another team's** recorded episode;
- replaying a sequence transcribed from **our own** recorded episodes;
- computing actions at runtime from the observation.

The third is obviously fine and is what we submit. The second we assume is fine,
since the source is our own play. The first we can't resolve from the rules
text, and it matters because episode replays are downloadable, so any team's
action sequence is available to every other team.

To be clear, we're asking what we are permitted to build. This isn't a complaint
about any specific submission and we're not asking you to comment on anyone
else's agent.

Thanks.

---

## Notes for the poster (not part of the post)

- Question 1 is now the higher-value ask and leads for that reason. It is the
  single unresolved input to whether the "we are ~2,300 points short on merit"
  premise is even true, and only the hosts can answer it.
- The earlier draft also asked whether the final rating is fitted from
  post-deadline episodes. **Removed — already answered officially** in topic
  731587: a single Bradley-Terry tournament over those two weeks determines the
  final leaderboard.
- The council's forecast of "silence or a stall" is **not supported by the
  record**: topic 731953 shows three detailed rules questions asked 08-01 and
  answered substantively on 08-04, with README updates. Expect a real answer in
  roughly three days.
- Deliberately names no team, links no notebook, and asks for no enforcement.
  Discussion 734000 is cited because it is the source of the 1,400-point figure
  and its author raised it publicly themselves.
- Aurelius' dealbreaker still stands regardless of the reply to question 2: we
  do not ship a transcribed route even if the answer is "permitted".
