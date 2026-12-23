# Best Before: Do Expiry Dates on AI Advice Keep Their Promises?

**Live app: [best-before-pied.vercel.app](https://best-before-pied.vercel.app)** | [Play the game](https://best-before-pied.vercel.app/#play) | [See the main finding](https://best-before-pied.vercel.app/#record)

When a model rejects someone, "algorithmic recourse" tells them what to change to be accepted. But the model keeps being retrained, so the advice can go stale. This project asks: **can each piece of advice carry an expiry date that is actually kept?**

![Main figure](main_figure.png)

(a) Share of advice still valid after each model update. (b) Broken promises at a 10% target, counted over everyone and among people actually given a date. (c) Share of people given a date. Bars in (b) are 95% intervals from resampling blocks of ten consecutive periods. Real streams only, 54 replays, 6 stream and model settings.

## Findings

1. **Minimum-effort advice expires almost at once.** On average 52% of it fails at the very next model update (48% to 57% across settings). Aiming 0.2 beyond the acceptance score cuts that to 8%, but asks people to change more.
2. **The usual guarantee hides broken promises.** Standard conformal prediction breaks 12.8% of promises counted over everyone, near its 10% target. Among people actually given a date, 23.6% break (95% interval 20.0% to 27.2%). People given no date count as "kept". For minimum-effort advice, 49% of issued dates break.
3. **Controlling the right quantity helps.** ShelfLife calibrates on issued dates only, treating each retraining period as one group. It breaks 11.3% (8.2% to 14.5%), but gives a date to 27% of people instead of 54%.

## Real loans (added second)

38,527 finished LendingClub loans, June 2007 to December 2011, in issue-month order. A class-balanced logistic model is retrained every 300 loans. Advice changes only what a borrower could change, within limits. Five seeds, 52 update periods, 95% intervals from blocks of ten periods, 10% target.

| Safety buffer | Rule | Issued dates that broke | People given a date | Mean length (updates) |
|---|---|---|---|---|
| None | ShelfLife | 7.1% (3.4 to 10.9) | 12% | 0.2 |
| None | Standard conformal | **21.1% (17.3 to 25.0)**, yet 9.6% over everyone | 45% | 1.2 |
| None | One shared date | none issued | 0% | 0 |
| 0.1 | ShelfLife | 4.9% (2.7 to 7.1) | 83% | 2.9 |
| 0.1 | Standard conformal | 10.4% (7.2 to 14.5) | 94% | 4.7 |
| 0.1 | One shared date | 6.5% (3.1 to 11.2) | 100% | 1.4 |
| 0.2 | ShelfLife | 5.4% (3.2 to 8.1) | 100% | 8.2 |
| 0.2 | Standard conformal | 8.6% (5.8 to 12.0) | 100% | 9.5 |
| 0.2 | One shared date | 7.8% (4.4 to 12.3) | 100% | 7.6 |

ShelfLife's broken share was within the target in all nine buffer and target settings (5%, 10%, 20%). All 27 rows are in `app/tests/loan_results.csv`. Two readings matter: the hidden-breakage finding repeats on lending data when many people get no date, and it nearly disappears when almost everyone gets one. With a 0.1 buffer, personal dates run twice as long as one shared date, though ShelfLife leaves 17% of people without one. ShelfLife is also conservative there: standard conformal gives longer dates at about the target rate.

Loan-specific limits: the lender had approved every loan in the file, so "rejected" means rejected by this replayed model. Outcomes are treated as known at once, but they really take years.

## What did not work (first three streams)

- **One shared date does as well as personal dates.** It breaks 8.4% (5.9% to 11.1%), covers 31% of people and has the same average length (0.65 updates, counting no date as 0). Personalisation has not yet earned its place.
- **ShelfLife is not reliable everywhere.** On the electricity data it breaks 20% to 50% of issued dates, depending on model and margin, and issues few of them (at most 17% of people).
- **Correcting from delayed feedback did not help** (11.8% broken, 24% of people covered).
- **Predicting who lasts longest is only modestly possible** (AUC 0.61 to 0.65 for surviving five updates). History features raised AUC, yet broke more promises than leaving them out (11.3% against 7.5%).

## Method

- Replay each stream in 150 periods. Retrain the model each period on the last three.
- Give up to 60 rejected cases per period advice: move toward the nearest accepted training case, stopping at the chosen margin.
- Record T, the number of further updates the advice survives without a break, up to 10.
- Fit a discrete-time survival model on features known when the advice is given.
- Issue the longest date whose predicted survival exceeds a cut. ShelfLife picks the smallest cut whose broken share among issued dates is at most the target on the last 20 completed periods, adding one imaginary period whose promises all break.
- Every quantity is one that would have been known at that time.

The method was chosen on simulated data. It was redesigned after a first pilot (one simulated and one electricity run) exposed finding 2. An early version was therefore seen on one real setting.

## Limits to state in the paper

- No finite-sample proof yet for ShelfLife. The guarantee is empirical.
- Electricity, weather and flight delays are standard drifting streams, not decisions about people. Real loans were added later; see above.
- People are assumed to follow the advice exactly, and following it does not change the model.
- Consecutive periods overlap, so they are not strictly exchangeable.

## Closest work

| Paper | What it does | What is different here |
|---|---|---|
| [De Toni et al., Time Can Invalidate Algorithmic Recourse](https://arxiv.org/abs/2410.08007) | Shows recourse decays; builds time-aware recourse | No per-person expiry date or coverage guarantee |
| [Fonseca et al., Setting the Right Expectations](https://arxiv.org/abs/2309.06969) | Simulates reliability with competing applicants | System-level measure, simulated data only |
| [Reinforcement Learning for Durable Algorithmic Recourse](https://arxiv.org/abs/2509.22102) | Recourse built to last a chosen horizon | One horizon set by the institution |
| [Upadhyay et al., ROAR](https://arxiv.org/abs/2102.13620) (abstract only) | Recourse robust to model shifts | Changes the advice, not a date on it |
| [Candès et al., Conformalized Survival Analysis](https://arxiv.org/abs/2103.09763) (abstract only) | Lower bounds on survival times | The marginal guarantee that finding 2 examines |
| [Jin and Candès](https://arxiv.org/abs/2210.01408), [Jin and Ren](https://arxiv.org/abs/2403.03868) (abstracts only) | Guarantees for selected cases | General theory; must be compared against directly |

That marginal guarantees can fail for selected cases is already known in statistics. The claim to novelty is showing it for recourse expiry, measuring its size, and proposing the expiry-date problem. The first four rows were read as automatic summaries or abstracts, so read the papers yourself before citing them. The novelty search was a handful of web searches, not a systematic review.

## Run the app in a terminal

```
python app/serve.py
```

It opens http://127.0.0.1:8000 in your browser. Press Ctrl+C to stop. It needs only Python 3 (use `python3` on Mac or Linux). Opening `index.html` by double-click does not work, because browsers block it from reading the loan file.

The app opens with a one-minute scroll story that explains the idea, then becomes a small dairy shop. **Play**: guess how long real advice will last, stamp the carton, and race ShelfLife over eight customers. **Try a person**: sliders that rescore an applicant live. **Results**: 100 cartons per method, counted over everyone or only over issued dates, which shows finding 2 directly. **Your data**: run it all on your own CSV.

Game scoring: +1 per update for a date that holds, -20 for one that breaks. Half the customers are drawn from people whose advice fails under at least one of the last five models, the rest from everyone. Nobody is picked by outcome. Over 20,000 simulated customers, ShelfLife averages 8.4 points per shift, standard conformal 6.2, and always stamping 3 loses 21. These game numbers are not paper results, because the customer mix is deliberately harder.

Fonts in `app/site/fonts` (Bowlby One, Figtree, VT323) are under the SIL Open Font License.

## Hosting

The app is live at https://best-before-pied.vercel.app. To host your own copy:

`vercel.json` is ready: static files from `app/site`, no build step. On vercel.com choose Add New, Project, import this repository, and click Deploy without changing any settings. Every push to `main` then updates the site.

## Run the tests

```
pip install -r requirements.txt -r app/requirements-test.txt
node --test --test-reporter=spec app/tests/engine.test.js     # 22 engine tests, about 3 minutes, needs Node 22
python app/tests/browser_test.py                              # 76 browser checks, needs Chrome
```

## Rerun the experiments

```
pip install -r requirements.txt
python run_experiments.py          # about 13 minutes on 2 cores, downloads the streams
python run_experiments.py --sba    # also uses real loans (see below)
```

The loan study and the web app are in `app/`: `node tests/loan_study.js` reruns the loan results, `node --test tests/engine.test.js` runs 22 engine tests, and `python3 tests/browser_test.py` runs 76 browser checks (needs Node 22, scikit-learn, SciPy, Playwright and Chrome). `app/prep_loans.py` rebuilds the loan file from the public LendingClub 2007-2011 case-study CSV.

The `--sba` option is an untested loader for a second loan dataset.

## Next steps, in order

1. Repeat the loan study with outcomes that arrive years late.
2. Compare directly with conformal selection and selection-conditional conformal methods.
3. Prove a bound for ShelfLife, or replace its cut with a method that has one.
4. Test on a second lending dataset, to see whether personal dates beat a shared date again.
