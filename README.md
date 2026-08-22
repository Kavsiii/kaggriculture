# Kaggriculture

This is my bot for the Kaggle [Kaggriculture](https://www.kaggle.com/competitions/kaggriculture)
competition. Two bots run two farms side by side for one 30-day season (720 turns).
They plant crops, keep animals, and sell everything into one shared market, so
prices drop when either bot sells a lot. The bot with the most money at the end wins.

I worked on it from 6 to 23 August 2026. This repo holds the bot, the tools I
built to test it, and notes on what worked and what did not.

## What the bot does

Each turn the bot looks at the game state and gives every worker a job.

- **Crops.** Mostly wheat and melon. Wheat is cheap and also feeds the animals.
  Melon earns the most per tile.
- **Animals.** Cows for milk and sheep for wool. Animals die if nobody feeds
  them, so feeding comes first.
- **Land.** The bot buys extra land early, once it can afford to work it.
- **Selling.** It sells what moves the price the least first, because the
  market is shared and every sale pushes the price down.
- **Wool check.** Only one shop type buys wool, and it does not show up in
  every game. The bot waits to buy most of its sheep until that shop exists.
  This was the last change (v20).

## How the code is split

```
game state ──► policy.py ──► "how many melons, cows, sheep? buy land?"
                  │
                  ▼
              main.py ──► one job per worker, nearest free worker gets it
                  │
                  ▼
           actions sent to the game
```

| File | What it does |
|---|---|
| [main.py](main.py) | The bot Kaggle runs. Turns the plan into worker jobs. |
| [policy.py](policy.py) | The few real choices: crop mix, herd size, when to buy land. |
| [fastsim.py](fastsim.py) | My own copy of the game engine. It gives the exact same results and runs about 3.9x faster. |
| [rollout.py](rollout.py) | Plays many games in parallel, with both bots swapping seats. |
| [route_mine.py](route_mine.py) | Turns recorded games of top players into opponents I can test against. |
| [ablate.py](ablate.py) | Tests one change at a time against those real opponents. |
| [ladder_ab.py](ladder_ab.py) | Compares two of my submissions on the real leaderboard. |
| [status.py](status.py) | Shows which two submissions are in the final and how they are doing. |
| [tools/](tools/) | Running a match, downloading replays, mining replays. |
| [versions/](versions/) | Every bot I shipped, plus [VERSIONS.md](versions/VERSIONS.md), the change log. |
| [NOTES.md](NOTES.md) | Full notes: game rules I checked in the engine code, experiments, dead ends. |
| [tests/](tests/) | 201 tests. Many compare my code against the real engine. |

## What I learned

| Problem | What I did about it |
|---|---|
| The docs said melon grows until day 12. In the engine it stops at day 10, so I wasted two days per tile. | I treat the engine code as the truth, not the docs. The organizers confirmed this. |
| Testing against the simple starter bot made every change look good, because that bot barely sells and leaves the market empty. | I only trust head-to-head games, both seat orders, on seeds I never tuned on. |
| My own copies of strong players turned out to be much weaker than the real ones. | I replayed real recorded games of top players and tested against those instead. |
| The best players were not running a smart policy. They replayed a fixed list of 719 moves. | I checked the rules: I am not allowed to ship someone else's recorded game, so I kept improving my own bot. |
| Uploading the same bot twice gave scores more than 100 points apart. | I stopped trusting small leaderboard differences and wrote [ladder_ab.py](ladder_ab.py) to show the error bar. |
| A game update cut town and shop demand without warning. Money per game fell by about 28%. | I re-measured everything on the new engine and changed the crop mix (v19). |

## Final submissions

Kaggle uses your latest two submissions for the final. Mine are:

- **v20** (`55698050`): the bot with the wool check.
- **v15** (`55625475`): an older, simpler bot, uploaded again to measure how
  much the score moves for the same code.

## Running it

You need Python 3.13 with `kaggle-environments` installed. I used the Anaconda
Python at `/opt/anaconda3/bin/python`.

```bash
python -m pytest -q             # 200 passed, 1 failed (an old check in ladder_ab.py)
python tools/run_match.py       # play main.py against the built-in bots
```

To submit, pack `main.py` and `policy.py` together. `main.py` alone does not work.

```bash
mkdir -p /tmp/sub && cp main.py policy.py /tmp/sub/
cd /tmp/sub && tar -czf submission.tar.gz main.py policy.py
kaggle competitions submit kaggriculture -f submission.tar.gz -m "message"
```

Unpack the file into an empty folder and run it there before you submit. That
catches a missing file before Kaggle does.

Replays, competition data and training runs are not in the repo. They are large
and can be downloaded again with the Kaggle CLI.
