import numpy as np

from nifty_analyser.eval import intraday_stats as st


def test_wilson_interval_contains_the_rate_and_widens_with_less_data():
    lo, hi = st.wilson_interval(60, 100)
    assert lo < 0.6 < hi and (hi - lo) > (st.wilson_interval(600, 1000)[1] - st.wilson_interval(600, 1000)[0]) and st.wilson_interval(0, 0) == (0.0, 1.0)


def test_bh_fdr_keeps_small_p_values_and_nothing_under_the_null():
    keep = st.bh_fdr([0.001, 0.009, 0.04, 0.5, 0.9], q=0.05)
    assert keep.tolist() == [True, True, False, False, False]
    assert st.bh_fdr([]).size == 0 and not st.bh_fdr([0.2, 0.3, 0.8]).any()


def _days(n_days=60, per_day=20):
    return np.repeat(np.arange(n_days), per_day)


def test_null_rules_give_at_most_five_percent_false_discoveries():
    rng = np.random.default_rng(7)
    days, false = _days(), 0
    trials = 40
    for k in range(trials):
        y = rng.standard_normal(days.size)
        sig = rng.random(days.size) < 0.4
        false += st.day_permutation_pvalue(sig, y, days, n_perm=300, seed=k) < 0.05
    assert false / trials <= 0.10   # nominal 5%, 40 draws: allow sampling noise
    ps = [st.day_permutation_pvalue(rng.random(days.size) < 0.4, rng.standard_normal(days.size), days, n_perm=300, seed=k) for k in range(40)]
    assert st.bh_fdr(ps).sum() <= 2   # after FDR control a null family yields (almost) no discoveries


def test_a_planted_effect_is_found_and_its_interval_excludes_zero():
    rng = np.random.default_rng(3)
    days = _days()
    sig = rng.random(days.size) < 0.4
    y = rng.standard_normal(days.size) + 0.6 * sig
    assert st.day_permutation_pvalue(sig, y, days, n_perm=500) < 0.01
    mean, lo, hi = st.day_block_bootstrap_ci(y[sig], days[sig], n_boot=500)
    assert lo > 0 and lo < mean < hi


def test_walk_forward_never_trains_on_or_beside_the_test_days():
    days = _days(80, 3)
    folds = list(st.purged_walk_forward(days, n_splits=4, min_train=20, purge=2))
    assert len(folds) == 4
    for train, test in folds:
        assert train.max() + 2 <= test.min() - 0 and set(train).isdisjoint(test)
    assert folds[1][0].size > folds[0][0].size   # expanding window
