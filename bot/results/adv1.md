# Adventure 1: the scripted bot with a scripted partner

**19 of 20 completed** (acceptance: at least 19). Bot = `scripted`; partner = the scripted brain or a training style, cycled; both sides; the bot's keys delayed 0-2 frames; 0-3 frames of random partner keys after the first frame. Every episode, with the bot's FSM trace and both players' inputs (run-length), is in `adv1_episodes.jsonl`. Written by `python bot/evaluate.py --adv1`.

| # | Seed | Bot side | Partner style | Delay | Outcome | Frames | Deaths | Grade | Bot FSM (frames per state) |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 424242 | fire | scripted | 0 | won | 1653 | - | B | Navigate 701, GoToDoor 354, Wait 291, HoldButton 172, PushBox 116, Retreat 19 |
| 1 | 432161 | water | partner-quick | 0 | won | 1944 | - | B | Navigate 925, Wait 464, GoToDoor 342, HoldButton 142, Retreat 54, PullLever 17 |
| 2 | 440080 | fire | partner-slow | 1 | won | 2020 | - | A | Navigate 656, GoToDoor 558, HoldButton 430, Wait 242, PushBox 117, PullLever 17 |
| 3 | 447999 | water | partner-hesitant | 1 | won | 2554 | - | C | HoldButton 888, Navigate 871, GoToDoor 504, Wait 226, PullLever 55, Retreat 10 |
| 4 | 455918 | fire | partner-sloppy-jumper | 2 | won | 2029 | - | B | Navigate 835, GoToDoor 504, HoldButton 371, Wait 144, PushBox 111, PullLever 64 |
| 5 | 463837 | water | scripted | 2 | won | 1687 | - | B | Navigate 875, GoToDoor 319, Wait 311, HoldButton 142, Retreat 24, PullLever 16 |
| 6 | 471756 | fire | partner-quick | 0 | won | 1799 | - | B | Navigate 699, GoToDoor 431, Wait 312, HoldButton 201, PushBox 116, Retreat 40 |
| 7 | 479675 | water | partner-slow | 0 | won | 2043 | - | B | Navigate 810, GoToDoor 539, HoldButton 473, Wait 208, PullLever 13 |
| 8 | 487594 | fire | partner-hesitant | 1 | won | 2398 | - | B | HoldButton 668, Navigate 653, GoToDoor 638, Wait 305, PushBox 117, PullLever 17 |
| 9 | 495513 | water | partner-sloppy-jumper | 1 | won | 2007 | - | B | Navigate 847, GoToDoor 592, Wait 313, HoldButton 157, PullLever 72, Retreat 26 |
| 10 | 503432 | fire | scripted | 2 | won | 1984 | - | A | Navigate 697, GoToDoor 585, HoldButton 309, Wait 213, PushBox 135, PullLever 45 |
| 11 | 511351 | water | partner-quick | 2 | won | 1919 | - | B | Navigate 851, GoToDoor 491, Wait 386, HoldButton 143, Retreat 32, PullLever 16 |
| 12 | 519270 | fire | partner-slow | 0 | won | 2445 | - | B | Navigate 757, GoToDoor 669, HoldButton 503, Wait 311, PushBox 116, PullLever 67, Retreat 22 |
| 13 | 527189 | water | partner-hesitant | 0 | won | 2188 | - | B | Navigate 901, HoldButton 546, GoToDoor 535, Wait 185, PullLever 13, Retreat 8 |
| 14 | 535108 | fire | partner-sloppy-jumper | 1 | won | 2279 | - | B | GoToDoor 844, Navigate 765, HoldButton 397, Wait 128, PushBox 128, PullLever 17 |
| 15 | 543027 | water | scripted | 1 | won | 1691 | - | B | Navigate 810, Wait 353, GoToDoor 333, HoldButton 136, PullLever 45, Retreat 14 |
| 16 | 550946 | fire | partner-quick | 2 | won | 2020 | - | A | Navigate 717, GoToDoor 565, HoldButton 350, Wait 221, PushBox 118, PullLever 49 |
| 17 | 558865 | water | partner-slow | 2 | won | 1982 | - | B | Navigate 840, HoldButton 465, GoToDoor 442, Wait 214, PullLever 21 |
| 18 | 566784 | fire | partner-hesitant | 0 | timeout | 3900 | - | - | GoToDoor 1464, HoldButton 1207, Navigate 672, Wait 399, PushBox 117, Retreat 35, PullLever 6 |
| 19 | 574703 | water | partner-sloppy-jumper | 0 | won | 2346 | - | C | Navigate 856, GoToDoor 807, HoldButton 495, Wait 175, PullLever 13 |

## Most common failures

1. timeout with the bot in GoToDoor (partner style partner-hesitant): 1 episode(s)

## Closest calls

The slowest wins (the time limit is 3900 frames), and where the time went:

- seed 447999, bot water, partner partner-hesitant, delay 1: won at frame 2554; the bot spent 226 frames waiting, 10 backing off after no progress, 888 holding a button.
- seed 519270, bot fire, partner partner-slow, delay 0: won at frame 2445; the bot spent 311 frames waiting, 22 backing off after no progress, 503 holding a button.
