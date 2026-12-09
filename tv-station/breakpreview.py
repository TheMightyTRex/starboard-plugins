"""What a break grid column plays, worked out with the stream's own rules (DASH-699, phase 3).

The studio draws a column's break as a timeline. So that the picture is what the stream does, this does not copy the rules: it runs
schedule.resolve_column, schedule.trim and the same fill rules the stream uses (plan_break_grid, plan_mid_grid) on a small set of
sample clips, or on the shortest real clip of each kind when the channel has them. tests/test_tv_station_p3.py checks the answers
against studio/test/fixtures/break_preview.json, which the studio's own front end tests read too, so the two cannot drift apart."""
import breakgrid
import schedule

SAMPLE = {"bumper": [4, 4, 4], "ident": [10, 10], "adverts": [30, 30, 20, 30, 15, 30], "psa": [35, 35, 35], "promo": [25, 25, 25, 25, 25, 25]}
LABEL = {"holding": "Waiting screen countdown", "back_soon": "Back soon", "fill": "Later and Coming up next cards"}


def sample_clips(shortest=None):
    """Clips to try the column on: a few of each kind, as long as the shortest real clip of that kind when it is known."""
    shortest = shortest or {}
    out = {}
    for kind, durs in SAMPLE.items():
        real = shortest.get(kind)
        out[kind] = [{"id": f"{kind}{i}", "dur": float(real) if real else float(d), "airs": 0} for i, d in enumerate(durs)]
    return {"bumpers": out["bumper"], "idents": out["ident"], "extras": out["adverts"], "psa": out["psa"], "fillers": out["promo"]}


def simulate(grid, c, gap, which, shortest=None):
    """One column's break in a gap of `gap` seconds: {"pieces": [{kind, label, start, seconds, elastic, counts_to}], "budget", "gap",
    "left_out": [labels]}. which is "between" (the break before the next programme, cards fill when there is no waiting screen)
    or "inside" (a break in a programme, `gap` being the longest break)."""
    column = grid["columns"][c]
    length = breakgrid.length_of(grid, c)
    gap = float(gap)
    budget = min(gap, float(length)) if length else gap
    clips = sample_clips(shortest)
    options = {"seed": 1, "cid": "preview", "ident_order": "random"}
    rng = schedule.Rng(7)
    has_elastic = any(it["kind"] in breakgrid.ELASTIC for it in column)
    between = which == "between"
    soft = min(schedule.CARD_SECONDS, gap) if between and not has_elastic else 0.0
    seq = schedule.resolve_column(column, clips, options, rng, gap, 0, budget, room=budget, reserve=soft, turn=0)
    if between and not has_elastic:
        j = len(seq)
        while j > 0 and seq[j - 1][0] == "ident":
            j -= 1
        seq.insert(j, ("fill", None))
    elif not between:
        seq = [(k, x) for k, x in seq]
    kept = schedule.trim(seq, budget, max(0.0, soft - (gap - budget)) if between else 0.0)
    gone = [x for x in seq if x not in kept]
    names = {k: v[0] for k, v in breakgrid.KINDS.items()}
    fixed = sum(float(x["dur"]) for _, x in kept if x)
    elastic = max(0.0, (gap if between else budget) - fixed)
    pieces, t = [], 0.0
    counts = {}
    for i, (kind, x) in enumerate(kept):
        if x:
            n = counts[kind] = counts.get(kind, 0) + 1
            total = sum(1 for k, _ in kept if k == kind)
            label = names.get(kind, kind) + (f" {n} of {total}" if total > 1 else "")
            sec = float(x["dur"])
        else:
            label, sec = LABEL.get(kind) or names.get(kind, kind), elastic
            if sec < 1 and kind != "fill":
                continue
        piece = {"kind": kind, "label": label, "start": round(t, 3), "seconds": round(sec, 3), "elastic": x is None}
        if kind in breakgrid.ELASTIC:
            piece["counts_to"] = round(sum(float(y["dur"]) for _, y in kept[i + 1:] if y), 3)  # the clock counts through what plays after it
        pieces.append(piece)
        t += sec
    return {"pieces": pieces, "budget": budget, "gap": gap, "left_out": [names.get(k, k) for k, _ in gone]}
