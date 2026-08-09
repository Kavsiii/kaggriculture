"""⛔ RETIRED 2026-08-09 — DO NOT GRADE WITH THIS.

The kill criteria in `kill_check.py` returned RETIRE: v18 read 48.6% win rate
on 72 ladder episodes against a 60.5% floor. Four instruments have now been
built and all four failed to predict a ladder outcome — this one worst of all.

This proxy carries the cohort's CONSTANTS inside OUR executor, which is a
weaker opponent than the real thing, not a faithful one: v15 beats it 100%
(+$12.1k) and loses 0/40 (-$40.6k) to a real transcribed route. It is
INVERTED by roughly $52,000. It also imports `main`, so changing the
executor moves the opponent.

Kept only so the historical numbers in NOTES.md can be reproduced. See the
instrument audit at the top of NOTES.md before using anything here.
"""

"""The public field's strategy, as a duel opponent.

Beating the previous version of our own agent turned out to prove almost
nothing: v11 beat v10 on 100% of holdout games and still loses to this
opponent 5-95. Every gate needs a duel against the field, not only against
our lineage.

The constants are the field's **standing tiles**, measured from replay
observations rather than from its PLANT actions -- crops get replanted and
wheat caps at 4 days, so its 66 wheat *plantings* are only ~31 simultaneous
tiles. Mapping plantings onto stock knobs is what made the first `wheat 66`
ablation meaningless.

Measured over 8 episodes / 16 player-episodes of
`kaggriculture-episodes-2026-08-04.zip`:

    strawberry  peak 40, late-median 38
    melon       peak 11, late-median  8
    wheat       peak 31, late-median  3
    cows 8, sheep 6, geese 0, 3 quadrants, land bought day 7 and day 10

⚠️ **It imports `main`, so it shares our executor — any change to main.py
changes this opponent too.** Executor A/Bs measured against it are
confounded: a carrier-sizing change moved "old vs field_proxy" from 100% to
80% on identical code, because the proxy had changed underneath. Before
doing executor work, freeze a snapshot (`git show HEAD:main.py > frozen.py`)
and duel that. Knob-only changes are unaffected.

This is a proxy, not the field agent itself. It runs inside OUR executor,
so it inherits our routing -- and the real field routes *better* than we do
(productive-action share 38.9% against our 33.9%). If anything it
understates the opposition. It also cannot adapt, where the real notebook
may. Treat a win here as necessary, not sufficient.
"""
import main
import policy


# Standing-tile constants; see the module docstring for provenance.
FIELD_KNOBS = {
    "strawberry_tiles": 40,
    "melon_tiles": 11,
    "wheat_tiles": 31,
    "targets": {"COW": 8, "SHEEP": 6},
    "land_quadrants": 3,
    "land_day": 7,
    "hires_per_turn": 4,
    "wheat_buffer_mult": 1.5,
}

POLICY = policy.HeuristicPolicy(**FIELD_KNOBS)


def agent(obs):
    return main.agent_with_policy(obs, POLICY)
